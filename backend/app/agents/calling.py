"""Calling agent: checks do_not_call, greets, plays the menu and records key presses."""
from typing import Any

from langgraph.types import interrupt

from app.db import mongo, postgres
from app.messages import appliance_name, say
from app.state import CallState


def start_call(state: CallState) -> dict[str, Any]:
    """Runs before every attempt, so do_not_call is always read fresh from the database."""
    customer = postgres.fetch_one("SELECT * FROM customers WHERE id = :id", id=state["customer_id"])
    attempt = state.get("attempt", 0) + 1
    if customer["do_not_call"]:
        save_response(state, "blocked", "do_not_call", attempt)
        decision = {"action": "block_call", "code": "DO_NOT_CALL",
                    "reason": "Customer is on the do-not-call list, so the call was not placed."}
        mongo.log_decision(state, decision, agent="calling_agent")
        return {"status": "blocked", "decision": decision, "reply": "", "attempt": attempt}

    visit = postgres.fetch_one("SELECT appliance FROM visits WHERE id = :id", id=state["visit_id"])
    slot = postgres.active_slot(state["visit_id"])
    language = customer["language"]
    intro = "intro_waiting" if state.get("waiting_id") else "intro"
    reply = say(language, intro, "menu", name=customer["name"], 
                appliance=appliance_name(visit["appliance"], language), slot=slot["slot"])
    return {"status": "active", "attempt": attempt, "language": language, "reply": reply}


def wait_for_customer(state: CallState) -> dict[str, Any]:
    """Pause the graph until the customer presses a key, speaks or fails to answer."""
    turn = interrupt({"waiting_for": "customer", "reply": state["reply"]})
    return {"turn": turn, "extraction": None, "danger": None, "opt_out": False}


def route_turn(state: CallState) -> str:
    return "detail_agent" if state["turn"]["type"] == "speech" else "calling_agent"


def calling_agent(state: CallState) -> dict[str, Any]:
    """Save a key press or a missed call, and count wrong keys."""
    turn = state["turn"]
    if turn["type"] == "no_answer":
        save_response(state, "no_answer", None)
        return {}
    if turn["value"] in ("1", "2", "3"):
        save_response(state, "key", turn["value"])
        return {}
    save_response(state, "wrong_key", turn["value"])
    return {"wrong_keys": state.get("wrong_keys", 0) + 1}


def save_response(state: CallState, kind: str, value: str | None, attempt: int | None = None) -> None:
    postgres.execute(
        """INSERT INTO call_responses (call_id, customer_id, visit_id, attempt, kind, value)
           VALUES (:call, :customer, :visit, :attempt, :kind, :value)""",
        call=state["call_id"], customer=state["customer_id"], visit=state["visit_id"],
        attempt=attempt or state["attempt"], kind=kind, value=value)
