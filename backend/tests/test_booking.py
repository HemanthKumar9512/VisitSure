"""The schedule can never hold two active bookings for one technician slot."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text

from app import config
from app.db import postgres

pytestmark = pytest.mark.usefixtures("fresh_data")


def test_seed_matches_the_brief() -> None:
    rows = postgres.schedule_by_technician(config.tomorrow())
    per_slot = [sum(r["slot"] == slot for r in rows) for slot in config.SLOTS]
    assert per_slot == [3, 3, 2, 2]
    assert postgres.free_slot_names(config.tomorrow()) == ["14-16", "16-18"]
    assert postgres.fetch_one("SELECT count(*) AS n FROM waiting_list")["n"] == 4


def test_two_simultaneous_bookings_only_one_wins() -> None:
    """Visits 1 and 2 ask for the last 14-16 place (technician 3) at the same moment."""
    barrier = Barrier(2)

    def attempt(visit_id: int) -> object:
        barrier.wait()
        try:
            return postgres.book_slot(visit_id, "14-16", technician_id=3)
        except postgres.SlotTaken as error:
            return error

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(attempt, [1, 2]))

    losers = [r for r in results if isinstance(r, postgres.SlotTaken)]
    assert len(losers) == 1
    assert "16-18" in losers[0].alternatives
    active = postgres.fetch_all("SELECT visit_id FROM schedule WHERE technician_id = 3 AND slot = '14-16' "
                                "AND status IN ('held', 'confirmed')")
    assert len(active) == 1
    loser_visit = ({1, 2} - {active[0]["visit_id"]}).pop()
    assert postgres.active_slot(loser_visit)["slot"] == "09-11"  # the loser keeps the old slot


def test_the_index_blocks_an_open_transaction() -> None:
    """Without our code: transaction B waits for A, then the database itself rejects B."""
    insert = text("INSERT INTO schedule (technician_id, visit_id, visit_date, slot, status) "
                  "VALUES (3, :visit, :day, '14-16', 'confirmed')")
    release = text("UPDATE schedule SET status = 'released' WHERE visit_id = :visit")
    day = config.tomorrow()

    def second() -> str:
        try:
            with postgres.get_engine().begin() as conn:
                conn.execute(release, {"visit": 2})
                conn.execute(insert, {"visit": 2, "day": day})
            return "booked"
        except postgres.IntegrityError:
            return "rejected"

    with ThreadPoolExecutor(1) as pool:
        with postgres.get_engine().begin() as first:
            first.execute(release, {"visit": 1})
            first.execute(insert, {"visit": 1, "day": day})
            waiting = pool.submit(second)
            with pytest.raises(TimeoutError):
                waiting.result(timeout=0.5)  # B is blocked while A is still open
        assert waiting.result(timeout=5) == "rejected"


def test_failed_reschedule_keeps_the_old_slot() -> None:
    with pytest.raises(postgres.SlotTaken) as error:
        postgres.book_slot(7, "11-13")
    assert error.value.alternatives == ["14-16", "16-18"]
    assert postgres.active_slot(7)["slot"] == "14-16"


def test_reschedule_frees_the_old_slot() -> None:
    postgres.book_slot(1, "16-18")
    assert postgres.active_slot(1)["slot"] == "16-18"
    assert "09-11" in postgres.free_slot_names(config.tomorrow())


def test_confirming_the_same_slot_keeps_the_technician() -> None:
    before = postgres.active_slot(10)
    after = postgres.book_slot(10, "16-18")
    assert (after["id"], after["technician_id"], after["status"]) == (before["id"], 3, "confirmed")


def test_waiting_customer_is_held_then_released() -> None:
    day = config.tomorrow()
    visit_id = postgres.hold_for_waiting(2, "14-16", 3, day)
    assert postgres.active_slot(visit_id)["status"] == "held"
    with pytest.raises(postgres.SlotTaken):
        postgres.hold_for_waiting(3, "14-16", 3, day)
    postgres.release_slot(visit_id, "cancelled")
    assert "14-16" in postgres.free_slot_names(day)
