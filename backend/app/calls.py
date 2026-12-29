"""Runs calls through the graph, and makes sure a failed call still reaches a human."""
import logging
import uuid
from collections.abc import Callable
from typing import Any

from bson import ObjectId
from langgraph.types import Command

from app import config
from app.agents.decision import fill_slot
from app.agents.handoff import apply_choice
from app.db import mongo, postgres
from app.graph import get_graph
from app.messages import say

logger = logging.getLogger(__name__)
on_event: Callable[[dict[str, Any]], None] = lambda event: None  # the API replaces this to send live updates


class CallNotActive(Exception):
    """The call is over, or is waiting for a human instead of the customer."""


def start_call(customer_id: int, visit_id: int, waiting_id: int | None = None) -> dict[str, Any]:
    customer = postgres.fetch_one("SELECT name, language FROM customers WHERE id = :id", id=customer_id)
    state = {"call_id": f"{'live' if config.workspace.get() == 'live' else 'call'}-{uuid.uuid4().hex[:10]}", "customer_id": customer_id,
             "customer_name": customer["name"], "visit_id": visit_id, "waiting_id": waiting_id,
             "language": customer["language"], "details": _known_details(visit_id)}
    mongo.start_transcript(state)
    on_event({"type": "call_started", "call_id": state["call_id"]})
    return _run(state["call_id"], state)


def _known_details(visit_id: int) -> dict[str, str]:
    """Real customers gave the problem and landmark when they booked, so the agent does not ask again."""
    if config.workspace.get() != "live":
        return {}
    visit = postgres.fetch_one("SELECT problem, landmark FROM visits WHERE id = :id", id=visit_id)
    return {name: value for name, value in visit.items() if value}


def send_turn(call_id: str, kind: str, value: str = "", trace_name: str = "visitsure_call") -> dict[str, Any]:
    """Pass one customer turn (key, speech or no_answer) to a waiting call."""
    if paused_at(call_id) != "wait_for_customer":
        raise CallNotActive(call_id)
    mongo.add_turn(call_id, "customer", value, kind)
    on_event({"type": "turn", "call_id": call_id})
    return _run(call_id, Command(resume={"type": kind, "value": value}), trace_name)


def resolve_case(case_id: str, action: str, note: str = "") -> dict[str, Any]:
    """A person closes a case. If the call is paused for them, the graph continues."""
    query = {"_id": ObjectId(case_id), "status": "open"}
    case = mongo.database().human_cases.find_one_and_update(
        query, {"$set": {"status": "resolved", "resolution": action, "note": note, "resolved_at": config.now()}})
    if case is None:
        raise ValueError("This case does not exist or is already closed")
    choice = {"action": action, "note": note}
    if paused_at(case["call_id"]) == "human_review" and str(_state(case["call_id"]).get("case_id")) == case_id:
        return _run(case["call_id"], Command(resume=choice))
    state = {**_state(case["call_id"]), "turn": None, "extraction": None}
    freed = apply_choice(state, choice)
    return {"call_id": case["call_id"], "status": "ended",
            "next_calls": [call for slot in freed if (call := fill_slot(slot, state))]}


def _thread(call_id: str, trace_name: str = "visitsure_call") -> dict[str, Any]:
    return {"configurable": {"thread_id": call_id}, "run_name": trace_name, "metadata": {"call_id": call_id}}


def _state(call_id: str) -> dict[str, Any]:
    return get_graph().get_state(_thread(call_id)).values


def paused_at(call_id: str) -> str | None:
    snapshot = get_graph().get_state(_thread(call_id))
    return snapshot.next[0] if snapshot.next else None


def _run(call_id: str, graph_input: Any, trace_name: str = "visitsure_call") -> dict[str, Any]:
    """Run the graph until it pauses or ends. An error marks the trace as failed, then a human gets the case."""
    try:
        for step in get_graph().stream(graph_input, _thread(call_id, trace_name), stream_mode="updates"):
            for node in step:
                on_event({"type": "node", "call_id": call_id, "node": node})
    except Exception as error:
        logger.error("Call %s failed: %s", call_id, error)
        return _recover(call_id, error)
    state = _state(call_id)
    if state["reply"]:
        mongo.add_turn(call_id, "agent", state["reply"])
    on_event({"type": "turn", "call_id": call_id, "status": state["status"]})
    return _view(state)


def _recover(call_id: str, error: Exception) -> dict[str, Any]:
    """The visit is left exactly as it was, and a person takes over."""
    state = _state(call_id)
    reason = f"The call stopped because of a system error ({type(error).__name__}); the visit is unchanged."
    mongo.log_decision(state, {"action": "handoff", "code": "SYSTEM_FAILURE", "reason": reason, "error": str(error)},
                       agent="call_runner")
    case_id = mongo.open_case(state, "SYSTEM_FAILURE", reason)
    reply = say(state["language"], "handoff")
    mongo.add_turn(call_id, "agent", reply)
    on_event({"type": "turn", "call_id": call_id, "status": "failed"})
    next_calls = [call for slot in state.get("freed", []) if (call := fill_slot(slot, state))]
    return {**_view(state), "status": "failed", "reply": reply, "case_id": case_id, "next_calls": next_calls,
            "error": str(error)}


def _view(state: dict[str, Any]) -> dict[str, Any]:
    keys = ("call_id", "customer_id", "customer_name", "visit_id", "waiting_id", "language", "status", "reply",
            "decision", "extraction", "case_id")
    return {key: state.get(key) for key in keys} | {"next_calls": state.get("next_calls", [])}
