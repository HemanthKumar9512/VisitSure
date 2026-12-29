"""The 8 required test cases as repeatable scripts.

The automated tests (fake model) and the real-model run use the same turns and the same checks.
"""
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app import calls, config
from app.db import mongo, postgres
from app.db.seed import reset

Turn = tuple[str, str]               # (kind, value)
Checks = dict[str, bool]


@dataclass
class Run:
    """What happened: the result and the visit's slot after the greeting and after every turn."""
    scenario: "Scenario"
    results: list[dict[str, Any]]
    slots: list[dict[str, Any] | None]

    @property
    def last(self) -> dict[str, Any]:
        return self.results[-1]

    @property
    def call_id(self) -> str:
        return self.results[0]["call_id"]

    def codes(self) -> list[str]:
        """Decision codes in order, for this call only."""
        return [d["code"] for d in mongo.database().decision_logs.find({"call_id": self.call_id}).sort("created_at", 1)]

    def case(self, kind: str) -> dict[str, Any] | None:
        return mongo.database().human_cases.find_one({"call_id": self.call_id, "kind": kind})

    def responses(self, kind: str) -> list[dict[str, Any]]:
        return postgres.fetch_all("SELECT * FROM call_responses WHERE call_id = :id AND kind = :kind ORDER BY id",
                                  id=self.call_id, kind=kind)


@dataclass(frozen=True)
class Scenario:
    number: int
    title: str
    customer_id: int
    turns: list[Turn]
    check: Callable[[Run], Checks]


def no_double_booking() -> bool:
    return not postgres.fetch_all("""SELECT technician_id, slot FROM schedule WHERE status IN ('held', 'confirmed')
                                     GROUP BY technician_id, visit_date, slot HAVING count(*) > 1""")


def same_slot(run: Run) -> bool:
    return run.slots[-1] is not None and run.slots[-1]["id"] == run.slots[0]["id"]


def check_wrong_key(run: Run) -> Checks:
    return {
        "all 3 wrong keys are saved": [r["value"] for r in run.responses("wrong_key")] == ["7", "7", "7"],
        "the menu is played again after the first two": all("Press 1" in r["reply"] or "1 दबाएँ" in r["reply"]
                                                           for r in run.results[1:3]),
        "a human case is open": run.case("WRONG_KEY_LIMIT") is not None and run.last["status"] == "human",
        "the visit is unchanged": same_slot(run) and run.slots[-1]["status"] == "held",
    }


def check_no_answer(run: Run) -> Checks:
    visit = postgres.fetch_one("SELECT status FROM visits WHERE id = :id", id=run.last["visit_id"])
    return {
        "every attempt is saved": [r["attempt"] for r in run.responses("no_answer")] == [1, 2, 3],
        "it retried twice": run.codes().count("NO_ANSWER_RETRY") == 2,
        "the visit is marked unconfirmed": visit["status"] == "unconfirmed",
        "a human decides and the slot is kept until then": run.case("NO_ANSWER_LIMIT") is not None and same_slot(run),
    }


def check_not_home(run: Run) -> Checks:
    return {
        "pressing 1 confirmed the visit": run.slots[1]["status"] == "confirmed",
        "the later statement overrides it": "NOT_HOME" in run.codes() and run.slots[2]["status"] == "held",
        "the old slot is kept while another is chosen": run.slots[2]["slot"] == "11-13",
        "the new slot is booked": run.slots[3] is not None and run.slots[3]["slot"] == "16-18"
                                  and run.slots[3]["status"] == "confirmed",
        "the old slot goes to a waiting customer": any(c["waiting_id"] for c in run.last["next_calls"]),
    }


def check_vague(run: Run) -> Checks:
    offers = run.results[2]["decision"]["offers"]
    return {
        "only free afternoon slots are offered": offers == ["14-16", "16-18"],
        "no slot is guessed": same_slot(run),
        "it asked twice for one exact slot": run.codes().count("SLOT_VAGUE") == 2,
        "then a human takes over": run.case("SLOT_STILL_UNCLEAR") is not None,
    }


def check_full_slot(run: Run) -> Checks:
    full = run.results[2]["decision"]
    return {
        "it says the slot is full": full["code"] == "SLOT_FULL",
        "it offers the nearest free slot": full["offers"] == ["14-16"],
        "the present slot is kept meanwhile": run.slots[2]["slot"] == "16-18",
        "the accepted slot is booked": run.slots[-1]["slot"] == "14-16" and run.slots[-1]["status"] == "confirmed",
        "nothing is double booked": no_double_booking(),
    }


def check_burning(run: Run) -> Checks:
    queue = mongo.open_cases()
    return {
        "the decision is an urgent handoff": run.last["decision"]["action"] == "urgent_handoff",
        "the safety message is given": "मेन स्विच" in run.last["reply"] or "switch it off" in run.last["reply"],
        "the case is urgent and first in the queue": queue[0]["kind"] == "DANGER" and queue[0]["priority"] == 1
                                                     and queue[0]["call_id"] == run.call_id,
        "normal questions stop": run.last["status"] == "human",
    }


def check_cost(run: Run) -> Checks:
    reply = run.results[2]["reply"]
    log = mongo.database().decision_logs.find_one({"call_id": run.call_id, "agent": "faq_agent"})
    return {
        "it says the final cost is not known": "not known" in reply or "cannot be known" in reply or "only after" in reply,
        "it gives the listed visit charge": "299" in reply,
        "it names the source": "price list" in reply,
        "no preferred slot is invented": run.last["extraction"]["preferred_slot"] is None,
        "the source is recorded": any(s.startswith("price-") for s in log["source_ids"]),
        "the question goes to a human": run.case("QUESTION") is not None,
        "the call still finishes": run.last["decision"]["code"] == "DETAILS_COMPLETE",
    }


def check_opt_out(run: Run) -> Checks:
    customer = postgres.fetch_one("SELECT * FROM customers WHERE id = :id", id=run.scenario.customer_id)
    second = calls.start_call(run.scenario.customer_id, run.last["visit_id"])
    case = run.case("OPT_OUT")
    return {
        "it apologises once and ends": "Sorry" in run.last["reply"] and run.last["status"] == "human",
        "do_not_call is saved": customer["do_not_call"] and customer["do_not_call_at"] is not None,
        "a second call is blocked": second["status"] == "blocked",
        "a human decides about the visit without calling": case is not None and case["may_call"] is False,
        "the visit is kept until then": same_slot(run),
    }


SCENARIOS = [
    Scenario(1, "Presses 7", 1, [("key", "7")] * 3, check_wrong_key),
    Scenario(2, "Does not answer", 2, [("no_answer", "")] * 3, check_no_answer),
    Scenario(3, "Presses 1, then says they will not be home", 4, [
        ("key", "1"), ("speech", "Actually, I will not be home"),
        ("speech", "4 to 6 in the evening is fine. The AC is not cooling and we live near City Mall."),
    ], check_not_home),
    Scenario(4, "Gives a vague time", 5, [
        ("key", "3"), ("speech", "Come sometime after lunch, maybe"),
        ("speech", "Maybe afternoon, I am not sure"), ("speech", "Any time after lunch, let us see"),
    ], check_vague),
    Scenario(5, "Asks for a full slot", 10, [
        ("key", "3"), ("speech", "Can you come between 9 and 11 in the morning?"),
        ("speech", "Okay, 2 to 4 works. The chimney suction is very low. We are near St Mary's Church."),
    ], check_full_slot),
    Scenario(6, "Reports a burning smell", 1, [
        ("key", "1"), ("speech", "मशीन से जलने की बदबू आ रही है"),
    ], check_burning),
    Scenario(7, "Asks what the repair will cost", 2, [
        ("key", "1"), ("speech", "How much will the repair cost?"),
        ("speech", "The fridge is not cooling at all. We are near Phoenix Mall."),
    ], check_cost),
    Scenario(8, "Says do not call me again", 5, [("speech", "Do not call me again")], check_opt_out),
]


def play(scenario: Scenario, pause: Callable[[], None] = lambda: None) -> Run:
    """Reset the data and play one scripted call. The screen passes a pause so people can follow."""
    reset()
    visit = postgres.fetch_one("SELECT id FROM visits WHERE customer_id = :c AND visit_date = :d",
                               c=scenario.customer_id, d=config.tomorrow())
    run = Run(scenario, [calls.start_call(scenario.customer_id, visit["id"])], [postgres.active_slot(visit["id"])])
    for kind, value in scenario.turns:
        pause()
        run.results.append(calls.send_turn(run.call_id, kind, value))
        run.slots.append(postgres.active_slot(visit["id"]))
    pause()
    return run
