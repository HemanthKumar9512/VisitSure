"""Answering questions from documents, and passing work to a human."""
from typing import Any

from langgraph.types import interrupt

from app import config, rag
from app.agents.decision import _missing
from app.db import mongo, postgres
from app.messages import offer, say
from app.state import CallState


def faq_agent(state: CallState) -> dict[str, Any]:
    """Answer from the FAQ and price list, then return to the unfinished part of the call."""
    language = state["language"]
    question = state["extraction"]["question"] or state["turn"]["value"]
    result = rag.answer_question(question, language)
    parts = [result.answer or say(language, "faq_unknown")]
    if any(source.startswith("price-") for source in result.source_ids):
        parts.insert(0, say(language, "from_price_list"))
    update: dict[str, Any] = {}
    if result.needs_human:
        if result.answer:
            parts.append(say(language, "faq_human"))
        reason = f"Question needs a person: {question}" + (f" ({result.note})" if result.note else "")
        update["case_id"] = mongo.open_case(state, "QUESTION", reason)
    mongo.log_decision(state, {
        "action": "answer_and_pass_to_human" if result.needs_human else "answer", "code": "FAQ",
        "reason": result.note or f"Answered from {', '.join(result.source_ids)}.", "source_ids": result.source_ids},
        agent="faq_agent")
    pending = _pending_prompt(state)
    if pending:
        return {**update, "reply": " ".join([*parts, pending])}
    slot = postgres.active_slot(state["visit_id"])["slot"]
    return {**update, "reply": " ".join([*parts, say(language, "complete", slot=slot)]), "status": "ended"}


def _pending_prompt(state: CallState) -> str:
    """What the agent was still waiting for before the question."""
    language = state["language"]
    if not state["menu_done"]:
        return say(language, "menu")
    parts = []
    if state["needs_new_slot"]:
        current = postgres.active_slot(state["visit_id"])
        free = [s for s in postgres.free_slot_names(config.tomorrow()) if s != current["slot"]]
        parts.append(offer(language, free or [current["slot"]]))
    parts += [say(language, f"ask_{name}") for name in _missing(state)]
    return " ".join(parts)


def route_faq(state: CallState) -> str:
    return "refill_slots" if state["status"] == "ended" else "wait_for_customer"


def open_human_case(state: CallState) -> dict[str, Any]:
    """Separate from human_review, because a node that pauses runs again from its first line."""
    decision = state["decision"]
    customer = postgres.fetch_one("SELECT do_not_call FROM customers WHERE id = :id", id=state["customer_id"])
    case_id = mongo.open_case(state, decision["code"], decision["reason"], urgent=decision["code"] == "DANGER",
                              may_call=not customer["do_not_call"])
    return {"case_id": case_id}


def human_review(state: CallState) -> dict[str, Any]:
    """Pause until a person chooses to keep or release the slot."""
    choice = interrupt({"waiting_for": "human", "case_id": state["case_id"], "options": ["keep", "release"]})
    return {"status": "ended", "freed": [*state.get("freed", []), *apply_choice(dict(state), choice)]}


def apply_choice(state: dict[str, Any], choice: dict[str, str]) -> list[dict[str, Any]]:
    """Carry out keep, release or answered; log it and return any slot it freed."""
    action, slot, freed = choice["action"], postgres.active_slot(state["visit_id"]), None
    if action == "keep" and slot:
        postgres.book_slot(state["visit_id"], slot["slot"])
    elif action == "release":
        freed = postgres.release_slot(state["visit_id"], "cancelled")
    if state.get("waiting_id") and action != "answered":
        postgres.execute("UPDATE waiting_list SET status = :s WHERE id = :id", id=state["waiting_id"],
                         s="booked" if action == "keep" else "declined")
    note = choice.get("note", "").strip()
    mongo.log_decision(state, {
        "action": f"human_{choice['action']}", "code": "HUMAN_DECISION",
        "reason": f"A person closed the case with: {choice['action']}." + (f" Note: {note}" if note else "")}, agent="human")
    return [{"slot": freed["slot"], "technician_id": freed["technician_id"]}] if freed else []
