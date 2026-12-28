"""Pure decision rules: facts in, one decision out. No model and no database here.

The order of the checks in `decide_reply` IS the priority of the rules.
"""
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

MAX_WRONG_KEYS = 3
MAX_CALL_ATTEMPTS = 3      # the first call plus two retries
MAX_CLARIFICATIONS = 2


@dataclass(frozen=True)
class Decision:
    action: str
    code: str
    reason: str
    slot: str | None = None
    offers: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ReplyFacts:
    """Everything the rules need to know about one spoken or typed reply."""
    intent: str
    current_slot: str | None
    free_slots: list[str]                # already ordered: nearest to the wanted slot first
    danger: str | None = None
    opt_out: bool = False
    preferred_slot: str | None = None
    slot_is_vague: bool = False
    needs_new_slot: bool = False         # the customer pressed 3 or will not be home
    menu_done: bool = True               # False until they press a valid key or ask for another time
    missing_fields: list[str] = field(default_factory=list)
    clarifications: int = 0
    text: str = ""


def decide_key(key: str, wrong_keys: int, has_free_slots: bool = True) -> Decision:
    """`wrong_keys` includes this key press if it was wrong."""
    if key == "1":
        return Decision("confirm", "KEY_CONFIRM", "Customer pressed 1 to confirm the visit.")
    if key == "2":
        return Decision("cancel", "KEY_CANCEL", "Customer pressed 2 to cancel, so the slot is freed.")
    if key == "3" and not has_free_slots:
        return Decision("handoff", "NO_FREE_SLOTS", "Customer wants another time but no slot is free, so a human will help.")
    if key == "3":
        return Decision("ask_new_slot", "KEY_RESCHEDULE",
                        "Customer pressed 3; the old slot is kept until a new one is booked.")
    if wrong_keys >= MAX_WRONG_KEYS:
        return Decision("handoff", "WRONG_KEY_LIMIT",
                        f"{wrong_keys} wrong keys, so a human should follow up; the visit is unchanged.")
    return Decision("replay_menu", "WRONG_KEY", f"Key {key} is not an option, so the menu is played again.")


def decide_no_answer(attempt: int, is_waiting: bool = False) -> Decision:
    if is_waiting:
        return Decision("cancel", "WAITING_NO_ANSWER",
                        "Waiting customer did not answer, so the hold is released and the next one is called.")
    if attempt < MAX_CALL_ATTEMPTS:
        return Decision("retry_call", "NO_ANSWER_RETRY", f"No answer on attempt {attempt}, so we will call again.")
    return Decision("unconfirmed", "NO_ANSWER_LIMIT",
                    f"No answer after {attempt} attempts; a human decides whether to keep the slot.")


def decide_reply(facts: ReplyFacts) -> Decision:
    # 1. Danger
    if facts.danger:
        also = " The customer also asked not to be called again." if facts.opt_out else ""
        return Decision("urgent_handoff", "DANGER",
                        f"Possible danger reported ({facts.danger}), so a human must act now.{also}")
    # 2. Do not call again
    if facts.opt_out:
        return Decision("opt_out", "OPT_OUT",
                        "Customer asked not to be called again; a human decides about the visit without calling.")
    # 3. Cancels, or will not be home
    if facts.intent == "cancel":
        return Decision("cancel", "SAID_CANCEL", "Customer said they want to cancel, so the slot is freed.")
    if facts.intent == "not_home" and facts.preferred_slot in (None, facts.current_slot):
        return _offer(facts, facts.free_slots, "NOT_HOME",
                      "Customer will not be home, which overrides any earlier confirmation.")
    # 4. Question
    if facts.intent == "question":
        return Decision("answer_question", "QUESTION", "Customer asked a question, so the FAQ and price list are checked.")
    # 5. Slot selection
    if facts.slot_is_vague:
        return _clarify_slot(facts)
    if facts.preferred_slot and facts.preferred_slot != facts.current_slot:
        return _choose_slot(facts, facts.preferred_slot)
    if facts.needs_new_slot and not facts.preferred_slot:
        return _clarify_slot(facts)
    # 6. Normal confirmation
    if not facts.menu_done:
        return _repeat_menu(facts)
    if facts.intent == "unclear" or facts.missing_fields:
        return _clarify_details(facts)
    return Decision("complete", "DETAILS_COMPLETE", "Visit confirmed and all details collected.",
                    slot=facts.current_slot)


def _repeat_menu(facts: ReplyFacts) -> Decision:
    if facts.clarifications >= MAX_CLARIFICATIONS:
        return Decision("handoff", "MENU_NOT_ANSWERED", "Customer spoke but did not choose an option, so a human will help.")
    return Decision("replay_menu", "MENU_NOT_ANSWERED", "Customer has not chosen an option yet, so the menu is repeated.")


def _choose_slot(facts: ReplyFacts, slot: str) -> Decision:
    if slot in facts.free_slots:
        return Decision("book", "SLOT_FREE", f"Requested slot {slot} is free, so it is booked.", slot=slot)
    return _offer(facts, facts.free_slots, "SLOT_FULL",
                  f"Requested slot {slot} is full, so the nearest free slots are offered.", slot=slot)


def _clarify_slot(facts: ReplyFacts) -> Decision:
    if facts.clarifications >= MAX_CLARIFICATIONS:
        return Decision("handoff", "SLOT_STILL_UNCLEAR",
                        f"Still no clear time after {MAX_CLARIFICATIONS} clarifications, so a human will help.")
    offers = slots_in_period(facts.text, facts.free_slots) or facts.free_slots
    return _offer(facts, offers, "SLOT_VAGUE", "No exact time was given, so free slots are offered instead of guessing.")


def _clarify_details(facts: ReplyFacts) -> Decision:
    missing = ", ".join(facts.missing_fields) or "a clear reply"
    if facts.clarifications >= MAX_CLARIFICATIONS:
        return Decision("handoff", "DETAILS_STILL_MISSING",
                        f"Still missing {missing} after {MAX_CLARIFICATIONS} clarifications, so a human will help.")
    return Decision("ask_details", "DETAILS_MISSING", f"Still needed: {missing}.")


def _offer(facts: ReplyFacts, offers: list[str], code: str, reason: str, slot: str | None = None) -> Decision:
    if not offers:
        return Decision("handoff", "NO_FREE_SLOTS", "No other slot is free tomorrow, so a human will help.")
    if code != "SLOT_VAGUE" and facts.clarifications >= MAX_CLARIFICATIONS:
        return Decision("handoff", "SLOT_STILL_UNCLEAR",
                        f"No slot agreed after {MAX_CLARIFICATIONS} clarifications, so a human will help.")
    return Decision("offer_slots", code, reason, slot=slot, offers=offers)


PERIODS = (
    (r"morning|\bsubah|before (lunch|noon)|सुबह", ("09-11", "11-13")),
    (r"evening|\bshaa?m\b|शाम", ("16-18",)),
    (r"afternoon|after (lunch|noon)|lunch ke ba+d|\bdopa?hai?r|\bdopehe?r|दोपहर|लंच के बाद|खाने के बाद", ("14-16", "16-18")),
)


def slots_in_period(text: str, free: list[str]) -> list[str]:
    """Free slots inside the part of the day the customer mentioned, if any."""
    for pattern, slots in PERIODS:
        if re.search(pattern, text.lower()):
            return [slot for slot in slots if slot in free]
    return []


def pick_waiting(slot: str, waiting: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Best customer for a freed slot: slot fit, then priority (1 is highest), then joining time."""
    def rank(customer: dict[str, Any]) -> tuple[bool, int, datetime]:
        return (slot not in customer["preferred_slots"], customer["priority"], customer["joined_at"])
    return min(waiting, key=rank, default=None)
