"""Decision agent: collects facts, asks policy.py what to do, carries it out and logs the reason."""
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from app import config, policy
from app.db import mongo, postgres
from app.messages import offer, say
from app.policy import Decision
from app.state import CallState

Update = dict[str, Any]


def decision_agent(state: CallState) -> Update:
    decision = _decide(state)
    update: Update = {}
    if decision.action == "book":
        try:
            update = _move_to(state, decision.slot)
        except postgres.SlotTaken as error:  # someone else took it a moment ago
            decision = _slot_just_taken(error)
    update |= EFFECTS[decision.action](state, decision)
    mongo.log_decision(state, asdict(decision))
    return {"decision": asdict(decision), **update}


def route_decision(state: CallState) -> str:
    action = state["decision"]["action"]
    if action == "retry_call":
        return "start_call"
    if action == "answer_question":
        return "faq_agent"
    if state["status"] == "human":
        return "open_human_case"
    return "refill_slots" if state["status"] == "ended" else "wait_for_customer"


# --- Facts and rules --------------------------------------------------------

def _decide(state: CallState) -> Decision:
    turn = state["turn"]
    if turn["type"] == "no_answer":
        return policy.decide_no_answer(state["attempt"], is_waiting=bool(state.get("waiting_id")))
    current = _current_slot(state)
    free = [s for s in postgres.free_slot_names(config.tomorrow()) if s != current]
    if turn["type"] == "key":
        return policy.decide_key(turn["value"], state.get("wrong_keys", 0), has_free_slots=bool(free))
    heard = state["extraction"]
    wanted = heard["preferred_slot"]
    return policy.decide_reply(policy.ReplyFacts(
        intent=heard["intent"], current_slot=current,
        free_slots=postgres.nearest_slots(wanted or current or config.SLOTS[0], free),
        danger=state["danger"], opt_out=state["opt_out"], preferred_slot=wanted,
        slot_is_vague=heard["slot_is_vague"], needs_new_slot=state["needs_new_slot"], menu_done=state["menu_done"],
        missing_fields=_missing(state), clarifications=state.get("clarifications", 0), text=turn["value"]))


def _current_slot(state: CallState) -> str | None:
    row = postgres.active_slot(state["visit_id"])
    return row["slot"] if row else None


def _missing(state: CallState) -> list[str]:
    return [name for name in ("problem", "landmark") if not state.get("details", {}).get(name)]


def _slot_just_taken(error: postgres.SlotTaken) -> Decision:
    if not error.alternatives:
        return Decision("handoff", "NO_FREE_SLOTS", "The slot was just taken and no other is free, so a human will help.")
    return Decision("offer_slots", "SLOT_FULL", f"Slot {error.slot} was just taken, so free slots are offered.",
                    slot=error.slot, offers=error.alternatives)


# --- What each action does --------------------------------------------------

def _questions(state: CallState) -> list[str]:
    return [f"ask_{name}" for name in _missing(state)]


def _move_to(state: CallState, slot: str) -> Update:
    """Book the slot; if the visit had a different one, remember that it is free now."""
    before = postgres.active_slot(state["visit_id"])
    after = postgres.book_slot(state["visit_id"], slot)
    if state.get("waiting_id"):
        _set_waiting(state, "booked")
    if before and before["id"] != after["id"]:
        return {"freed": _add_freed(state, before)}
    return {}


def _add_freed(state: CallState, row: dict[str, Any]) -> list[dict[str, Any]]:
    return [*state.get("freed", []), {"slot": row["slot"], "technician_id": row["technician_id"]}]


def _set_waiting(state: CallState, status: str) -> None:
    postgres.execute("UPDATE waiting_list SET status = :s WHERE id = :id", s=status, id=state["waiting_id"])


def _confirm(state: CallState, decision: Decision) -> Update:
    slot = _current_slot(state)
    _move_to(state, slot)
    if not _questions(state):  # everything is known already, so the call can end here
        return {"reply": say(state["language"], "complete", slot=slot), "status": "ended", "menu_done": True}
    reply = say(state["language"], "confirmed", *_questions(state), "ask_time_ok", slot=slot)
    return {"reply": reply, "menu_done": True, "needs_new_slot": False}


def _cancel(state: CallState, decision: Decision) -> Update:
    freed = postgres.release_slot(state["visit_id"], "cancelled")
    if state.get("waiting_id"):
        _set_waiting(state, "no_answer" if decision.code == "WAITING_NO_ANSWER" else "declined")
    return {"reply": say(state["language"], "cancelled"), "status": "ended",
            "freed": _add_freed(state, freed) if freed else state.get("freed", [])}


def _ask_new_slot(state: CallState, decision: Decision) -> Update:
    current = _current_slot(state)
    free = [s for s in postgres.free_slot_names(config.tomorrow()) if s != current]
    reply = " ".join([say(state["language"], "keep_until_new"), offer(state["language"], free),
                      say(state["language"], *_questions(state))])
    return {"reply": reply.strip(), "menu_done": True, "needs_new_slot": True}


def _replay_menu(state: CallState, decision: Decision) -> Update:
    if state["turn"]["type"] == "key":
        return {"reply": say(state["language"], "wrong_key", "menu", key=state["turn"]["value"])}
    return {"reply": say(state["language"], "not_understood", "menu"), **_count_clarification(state)}


def _count_clarification(state: CallState) -> Update:
    return {"clarifications": state.get("clarifications", 0) + 1}


def _offer_slots(state: CallState, decision: Decision) -> Update:
    language, extra = state["language"], {}
    if decision.code == "NOT_HOME":
        opening = say(language, "not_home")
        # The visit is no longer confirmed, but the old slot is kept until a new one is booked.
        postgres.unconfirm(state["visit_id"])
    elif decision.code == "SLOT_FULL":
        opening = say(language, "slot_full", slot=decision.slot)
    else:
        opening, extra = say(language, "need_exact"), {"needs_new_slot": True}
    return {"reply": f"{opening} {offer(language, decision.offers)}", "menu_done": True, **extra,
            **_count_clarification(state)}


def _ask_details(state: CallState, decision: Decision) -> Update:
    asks = _questions(state) or ["ask_time_ok"]
    # Naming the present slot settles the time, so only the other details are still open.
    slot_settled = state["extraction"]["preferred_slot"] is not None
    return {"reply": say(state["language"], "not_understood", *asks), **_count_clarification(state),
            "needs_new_slot": state["needs_new_slot"] and not slot_settled}


def _booked(state: CallState, decision: Decision) -> Update:
    done = not _missing(state)
    reply = say(state["language"], "complete" if done else "booked", *_questions(state), slot=decision.slot)
    return {"reply": reply, "status": "ended" if done else "active", "menu_done": True,
            "needs_new_slot": False, "clarifications": 0}


def _complete(state: CallState, decision: Decision) -> Update:
    _move_to(state, decision.slot)
    return {"reply": say(state["language"], "complete", slot=decision.slot), "status": "ended"}


def _handoff(state: CallState, decision: Decision) -> Update:
    return {"reply": say(state["language"], "handoff"), "status": "human"}


def _urgent_handoff(state: CallState, decision: Decision) -> Update:
    if state["opt_out"]:
        postgres.set_do_not_call(state["customer_id"])
    if _current_slot(state):
        postgres.unconfirm(state["visit_id"])  # the slot is kept, but a person must decide about it
    key = "gas" if "gas" in state["danger"].lower() else "danger"
    return {"reply": say(state["language"], key), "status": "human"}


def _opt_out(state: CallState, decision: Decision) -> Update:
    postgres.set_do_not_call(state["customer_id"])
    reply = {"reply": say(state["language"], "opt_out")}
    if state.get("waiting_id"):  # there is no earlier visit for a human to decide about
        return {**_cancel(state, decision), **reply}
    return {**reply, "status": "human"}


def _unconfirmed(state: CallState, decision: Decision) -> Update:
    postgres.execute("UPDATE visits SET status = 'unconfirmed' WHERE id = :id", id=state["visit_id"])
    return {"reply": say(state["language"], "gave_up"), "status": "human"}


EFFECTS: dict[str, Callable[[CallState, Decision], Update]] = {
    "confirm": _confirm,
    "cancel": _cancel,
    "ask_new_slot": _ask_new_slot,
    "replay_menu": _replay_menu,
    "offer_slots": _offer_slots,
    "ask_details": _ask_details,
    "book": _booked,
    "complete": _complete,
    "handoff": _handoff,
    "urgent_handoff": _urgent_handoff,
    "opt_out": _opt_out,
    "unconfirmed": _unconfirmed,
    "retry_call": lambda state, decision: {"reply": say(state["language"], "no_answer")},
    "answer_question": lambda state, decision: {},
}


# --- Freed slots and the waiting list ---------------------------------------

def refill_slots(state: CallState) -> Update:
    """Runs when the call is over: hold each freed slot for the best waiting customer."""
    next_calls = [call for freed in state.get("freed", []) if (call := fill_slot(freed, state))]
    return {"next_calls": next_calls, "freed": []}


def fill_slot(freed: dict[str, Any], state: CallState) -> dict[str, Any] | None:
    """Hold the slot and return the call to make. It is booked only if that customer confirms."""
    waiting = postgres.fetch_all("""SELECT w.*, c.name FROM waiting_list w JOIN customers c ON c.id = w.customer_id
                                    WHERE w.status = 'waiting' AND NOT c.do_not_call""")
    chosen = policy.pick_waiting(freed["slot"], waiting)
    log = {"slot": freed["slot"], "technician_id": freed["technician_id"]}
    if chosen is None:
        mongo.log_decision({"call_id": state["call_id"]}, {
            **log, "action": "leave_free", "code": "WAITING_LIST_EMPTY",
            "reason": f"Slot {freed['slot']} is free, but no waiting customer is left to call."})
        return None
    try:
        visit_id = postgres.hold_for_waiting(chosen["id"], freed["slot"], freed["technician_id"], config.tomorrow())
    except postgres.SlotTaken:
        return None  # another call booked it first, so there is nothing to fill
    fit = "prefers this slot" if freed["slot"] in chosen["preferred_slots"] else "is the best remaining match"
    mongo.log_decision(
        {"call_id": state["call_id"], "customer_id": chosen["customer_id"], "customer_name": chosen["name"],
         "visit_id": visit_id},
        {**log, "action": "hold_for_waiting", "code": "WAITING_LIST_MATCH",
         "reason": f"{chosen['name']} {fit} (priority {chosen['priority']}), so slot {freed['slot']} is held until they confirm."})
    return {"customer_id": chosen["customer_id"], "visit_id": visit_id, "waiting_id": chosen["id"]}
