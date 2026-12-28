from app import config, day
from app.db import mongo, postgres


def test_full_day(fake_model) -> None:
    finished = day.run_day()
    assert {r["customer_id"] for r in finished} == set(range(1, 15))  # all 10, then all 4 waiting customers
    assert day.double_bookings() == []
    schedule = postgres.schedule_by_technician(config.tomorrow())
    assert len(schedule) <= 12
    decisions = list(mongo.database().decision_logs.find())
    assert decisions and all(d["reason"].strip() for d in decisions)
    assert day.impact()["refilled_slots"] == 3
    assert mongo.open_cases()[0]["kind"] == "DANGER"
    # nobody is left unhandled: every booked visit is confirmed, cancelled or with a human
    with_human = {c["visit_id"] for c in mongo.open_cases()}
    for visit in postgres.fetch_all("SELECT id, status FROM visits"):
        assert visit["status"] in ("confirmed", "cancelled") or visit["id"] in with_human
