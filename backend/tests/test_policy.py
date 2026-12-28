from datetime import datetime

import pytest

from app import policy, safety
from app.policy import ReplyFacts, decide_key, decide_no_answer, decide_reply

FREE = ["14-16", "16-18"]


def facts(**changes) -> ReplyFacts:
    return ReplyFacts(**{"intent": "provide_details", "current_slot": "09-11", "free_slots": FREE, **changes})


def test_keys() -> None:
    assert [decide_key(k, 0).action for k in "123"] == ["confirm", "cancel", "ask_new_slot"]
    assert [decide_key("7", n).action for n in (1, 2, 3)] == ["replay_menu", "replay_menu", "handoff"]


def test_no_answer_retries_twice() -> None:
    assert [decide_no_answer(n).action for n in (1, 2, 3)] == ["retry_call", "retry_call", "unconfirmed"]


def test_rule_priority() -> None:
    everything = dict(danger="burning", opt_out=True, intent="cancel", preferred_slot="14-16")
    assert decide_reply(facts(**everything)).action == "urgent_handoff"
    assert decide_reply(facts(**{**everything, "danger": None})).action == "opt_out"
    assert decide_reply(facts(**{**everything, "danger": None, "opt_out": False})).action == "cancel"
    assert decide_reply(facts(intent="question", preferred_slot="14-16")).action == "answer_question"


def test_slots() -> None:
    assert decide_reply(facts(preferred_slot="14-16")).action == "book"
    full = decide_reply(facts(preferred_slot="11-13"))
    assert (full.action, full.code, full.offers) == ("offer_slots", "SLOT_FULL", FREE)
    assert decide_reply(facts(preferred_slot="11-13", free_slots=[])).code == "NO_FREE_SLOTS"
    assert decide_reply(facts(intent="not_home")).offers == FREE
    assert decide_reply(facts(intent="not_home", preferred_slot="16-18")).action == "book"
    assert decide_reply(facts(needs_new_slot=True)).action == "offer_slots"


def test_vague_slot_goes_to_a_human_after_two_clarifications() -> None:
    vague = dict(slot_is_vague=True, text="Come sometime after lunch, maybe", free_slots=["11-13", *FREE])
    results = [decide_reply(facts(**vague, clarifications=n)) for n in (0, 1, 2)]
    assert [r.action for r in results] == ["offer_slots", "offer_slots", "handoff"]
    assert results[0].offers == FREE


def test_details() -> None:
    assert decide_reply(facts()).action == "complete"
    assert decide_reply(facts(missing_fields=["landmark"])).action == "ask_details"
    assert decide_reply(facts(missing_fields=["landmark"], clarifications=2)).action == "handoff"


@pytest.mark.parametrize("text", [
    "There is a burning smell from the fridge", "Machine se jalne ki badbu aa rahi hai", "मशीन से जलने की बदबू आ रही है",
    "smoke is coming out", "dhuan nikal raha hai", "धुआं निकल रहा है", "I saw sparks", "chingari nikli", "चिंगारी निकली",
    "it gave me a shock", "current lagta hai", "करंट लगता है", "gas smell in kitchen", "gas ki badbu", "गैस की बदबू है",
])
def test_danger_phrases(text: str) -> None:
    assert safety.danger_in(text)


@pytest.mark.parametrize("text", [
    "Do not call me again", "don’t call me", "Stop calling", "mujhe call mat karo", "dobara phone mat karna",
    "मुझे कॉल मत करो", "दोबारा फोन मत कीजिए",
])
def test_opt_out_phrases(text: str) -> None:
    assert safety.opt_out_in(text)


@pytest.mark.parametrize("text", [
    "The washing machine does not spin", "Near the gas agency", "मशीन चल नहीं रही", "Please call me before coming",
    "AC thanda nahi kar raha", "jaldi aa jaiye",
])
def test_ordinary_replies_do_not_trigger(text: str) -> None:
    assert safety.danger_in(text) is None and not safety.opt_out_in(text)


def test_waiting_order_is_fit_then_priority_then_time() -> None:
    def person(name: str, priority: int, day: int, slots: list[str]) -> dict:
        return {"name": name, "priority": priority, "joined_at": datetime(2026, 1, day), "preferred_slots": slots}
    people = [person("urgent, wrong slot", 1, 1, ["16-18"]), person("late", 2, 9, ["09-11"]),
              person("early", 2, 3, ["09-11"]), person("low", 3, 1, ["09-11"])]
    assert policy.pick_waiting("09-11", people)["name"] == "early"
    assert policy.pick_waiting("16-18", people)["name"] == "urgent, wrong slot"
    assert policy.pick_waiting("09-11", []) is None
