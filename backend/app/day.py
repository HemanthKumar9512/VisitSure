"""The full-day simulation: call all 10 customers, refill freed slots, and measure the result."""
from collections import deque
from collections.abc import Callable
from typing import Any

from app import calls, config
from app.db import mongo, postgres
from app.db.seed import reset

# What each simulated customer does, by customer id. 11 to 14 are on the waiting list.
SCRIPT: dict[int, list[tuple[str, str]]] = {
    1: [("key", "1"), ("speech", "मशीन कपड़े नहीं सुखा रही है। हम हनुमान मंदिर के पास रहते हैं।")],
    2: [("key", "2")],
    3: [("no_answer", "")] * 3,
    4: [("key", "1"), ("speech", "Actually, I will not be home"),
        ("speech", "4 to 6 in the evening is fine. The AC is not cooling and we live near City Mall.")],
    5: [("speech", "Do not call me again")],
    6: [("key", "3"), ("speech", "दोपहर 2 से 4 ठीक रहेगा। गीज़र का पानी गरम नहीं होता। बस स्टैंड के पास है।")],
    7: [("key", "1"), ("speech", "There is a burning smell from the dishwasher")],
    8: [("key", "1"), ("speech", "TV mein picture nahi aa rahi, gurudwara ke paas ghar hai")],
    9: [("key", "1"), ("speech", "visit charge kitna hai?"), ("speech", "Mixer ki motor jam hai, SBI bank ke saamne")],
    10: [("key", "7"), ("key", "1"), ("speech", "The chimney suction is low. We are near St Mary's Church.")],
    11: [("key", "1"), ("speech", "Fridge bilkul band hai, railway station ke paas")],
    12: [("key", "1"), ("speech", "The washing machine will not start. Our house is next to Apollo Pharmacy.")],
    13: [("key", "2")],
    14: [("key", "1"), ("speech", "गीज़र चालू नहीं होता। सरकारी स्कूल के सामने।")],
}


def run_day(pause: Callable[[], None] = lambda: None) -> list[dict[str, Any]]:
    """Calls are made one by one. A waiting customer is called as soon as a slot is held for them."""
    reset()
    visits = postgres.fetch_all("SELECT id AS visit_id, customer_id FROM visits WHERE visit_date = :d ORDER BY id",
                                d=config.tomorrow())
    queue: deque[dict[str, Any]] = deque(visits)
    finished = []
    while queue:
        result = play_call(**queue.popleft(), pause=pause)
        queue.extendleft(reversed(result["next_calls"]))
        finished.append(result)
    return finished


def play_call(customer_id: int, visit_id: int, waiting_id: int | None = None,
              pause: Callable[[], None] = lambda: None) -> dict[str, Any]:
    result = calls.start_call(customer_id, visit_id, waiting_id)
    for kind, value in SCRIPT[customer_id]:
        if result["status"] != "active":
            break
        pause()
        result = calls.send_turn(result["call_id"], kind, value)
    pause()  # let the last reply finish before the next call starts
    return result


def impact() -> dict[str, int]:
    """Counted from the current data, never typed in by hand."""
    def count(sql: str, **params: Any) -> int:
        return postgres.fetch_one(sql, **params)["n"]
    cases = mongo.database().human_cases
    today = {"created_at": {"$gte": config.now().replace(hour=0, minute=0, second=0, microsecond=0)}}
    return {
        "confirmed_visits": count("SELECT count(*) AS n FROM schedule WHERE status = 'confirmed' AND visit_date = :day",
                                  day=config.tomorrow()),
        "refilled_slots": count("SELECT count(*) AS n FROM waiting_list WHERE status = 'booked'"),
        "urgent_cases": cases.count_documents({**today, "kind": "DANGER"}),
        "other_human_cases": cases.count_documents({**today, "kind": {"$ne": "DANGER"}}),
        "double_bookings": len(double_bookings()),
    }


def double_bookings() -> list[dict[str, Any]]:
    return postgres.fetch_all("""SELECT technician_id, visit_date, slot, count(*) AS n FROM schedule
                                 WHERE status IN ('held', 'confirmed')
                                 GROUP BY technician_id, visit_date, slot HAVING count(*) > 1""")
