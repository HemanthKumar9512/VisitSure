"""Behaviour around the edges of a call: refills, failures, humans and checked answers."""
import pytest

from app import calls, config, rag
from app.db import mongo, postgres
from tests.fake_model import heard


def status_of(waiting_id: int) -> str:
    return postgres.fetch_one("SELECT status FROM waiting_list WHERE id = :id", id=waiting_id)["status"]


def cancel_visit_1() -> dict:
    """Customer 1 cancels 09-11. Vikram (waiting 1) prefers it and has the best priority."""
    call = calls.start_call(1, 1)
    return calls.send_turn(call["call_id"], "key", "2")["next_calls"][0]


def test_freed_slot_is_held_and_booked_only_after_confirmation(fake_model) -> None:
    offer = cancel_visit_1()
    assert offer["waiting_id"] == 1
    assert postgres.active_slot(offer["visit_id"])["status"] == "held"
    call = calls.start_call(**offer)
    calls.send_turn(call["call_id"], "key", "1")
    assert postgres.active_slot(offer["visit_id"])["status"] == "confirmed"
    assert status_of(1) == "booked"


@pytest.mark.parametrize("turn, status", [(("key", "2"), "declined"), (("no_answer", ""), "no_answer")])
def test_next_customer_is_tried_when_the_first_does_not_take_it(fake_model, turn, status) -> None:
    offer = cancel_visit_1()
    call = calls.start_call(**offer)
    result = calls.send_turn(call["call_id"], *turn)
    assert status_of(1) == status
    assert postgres.active_slot(offer["visit_id"]) is None
    assert result["next_calls"][0]["waiting_id"] == 4  # the only other customer who prefers 09-11


def test_model_failure_keeps_the_visit_and_opens_a_case(fake_model) -> None:
    model = fake_model(replies={"broken": ValueError("not JSON")})
    call = calls.start_call(1, 1)
    calls.send_turn(call["call_id"], "key", "1")
    before = postgres.active_slot(1)
    result = calls.send_turn(call["call_id"], "speech", "broken")
    assert (result["status"], model.calls) == ("failed", 2)  # tried once more, then gave up
    assert postgres.active_slot(1) == before
    assert mongo.open_cases()[0]["kind"] == "SYSTEM_FAILURE"


def test_model_failure_does_not_hide_a_danger(fake_model) -> None:
    text = "There is smoke, do not call me again"
    fake_model(replies={text: ValueError("not JSON")})
    call = calls.start_call(1, 1)
    result = calls.send_turn(call["call_id"], "speech", text)
    assert result["decision"]["action"] == "urgent_handoff"
    assert postgres.fetch_one("SELECT do_not_call FROM customers WHERE id = 1")["do_not_call"]


def test_model_alone_can_report_a_danger(fake_model) -> None:
    fake_model(replies={"it buzzes and tingles my hand": heard(is_urgent=True, urgency_reason="electric tingling")})
    call = calls.start_call(1, 1)
    assert calls.send_turn(call["call_id"], "speech", "it buzzes and tingles my hand")["status"] == "human"


def test_human_can_release_a_slot_and_it_is_refilled(fake_model) -> None:
    call = calls.start_call(1, 1)
    for _ in range(3):
        result = calls.send_turn(call["call_id"], "no_answer")
    after = calls.resolve_case(result["case_id"], "release")
    assert after["next_calls"][0]["waiting_id"] == 1
    assert postgres.fetch_one("SELECT status FROM visits WHERE id = 1")["status"] == "cancelled"
    with pytest.raises(ValueError):
        calls.resolve_case(result["case_id"], "release")


def test_a_finished_call_accepts_no_more_turns(fake_model) -> None:
    call = calls.start_call(1, 1)
    calls.send_turn(call["call_id"], "key", "2")
    with pytest.raises(calls.CallNotActive):
        calls.send_turn(call["call_id"], "key", "1")


def test_every_turn_and_decision_is_saved(fake_model) -> None:
    call = calls.start_call(1, 1)
    calls.send_turn(call["call_id"], "key", "7")
    turns = mongo.database().call_transcripts.find_one({"call_id": call["call_id"]})["turns"]
    assert [t["speaker"] for t in turns] == ["agent", "customer", "agent"]
    assert all(d["reason"] and "\n" not in d["reason"] for d in mongo.database().decision_logs.find())


def test_rescheduling_when_nothing_is_free_goes_to_a_human(fake_model) -> None:
    postgres.hold_for_waiting(2, "14-16", 3, config.tomorrow())
    postgres.hold_for_waiting(3, "16-18", 2, config.tomorrow())
    call = calls.start_call(1, 1)
    assert calls.send_turn(call["call_id"], "key", "3")["decision"]["code"] == "NO_FREE_SLOTS"


SOURCES = {"price-visit": "The visit charge is ₹299.", "faq-hours": "Visits are from 9 AM to 6 PM."}


@pytest.mark.parametrize("answer, ids, accepted", [
    ("The visit charge is ₹299.", ["price-visit"], True),
    ("विज़िट का शुल्क ₹२९९ है।", ["price-visit"], True),
    ("The repair costs ₹1,500.", ["price-visit"], False),
    ("The visit charge is ₹299.", ["faq-hours"], False),
    ("The visit charge is ₹299.", [], False),
    ("The visit charge is ₹299.", ["made-up"], False),
])
def test_answers_need_a_real_source_and_real_numbers(answer: str, ids: list[str], accepted: bool) -> None:
    assert (rag.check_answer(answer, ids, SOURCES) is None) == accepted
