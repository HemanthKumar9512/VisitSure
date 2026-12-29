"""All PostgreSQL reads and writes for visits and the schedule.

A schedule row is 'held' until the customer confirms, then 'confirmed'.
'released' rows are history and never block a slot.
"""
from collections.abc import Sequence
from datetime import date
from typing import Any

import psycopg.errors
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import IntegrityError, OperationalError

from app import config

ACTIVE = "status IN ('held', 'confirmed')"
Row = dict[str, Any]


class SlotTaken(Exception):
    """The slot is full. `alternatives` lists the slots that are still free."""

    def __init__(self, slot: str, alternatives: list[str]):
        super().__init__(f"Slot {slot} is full; free slots: {alternatives or 'none'}")
        self.slot = slot
        self.alternatives = alternatives


def make_engine(url: str, schema: str) -> Engine:
    # SQLAlchemy needs the driver name; the plain URL is kept in .env for psycopg.
    return create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1), pool_pre_ping=True,
                         connect_args={"options": f"-csearch_path={schema}"})


_engines = {"demo": make_engine(config.DATABASE_URL, "public"), "live": make_engine(config.DATABASE_URL, "live")}


def get_engine() -> Engine:
    """The same SQL runs in both workspaces; only the schema it reads is different."""
    return _engines[config.workspace.get()]


def fetch_all(sql: str, **params: Any) -> list[Row]:
    with get_engine().connect() as conn:
        return [dict(row) for row in conn.execute(text(sql), params).mappings()]


def fetch_one(sql: str, **params: Any) -> Row | None:
    rows = fetch_all(sql, **params)
    return rows[0] if rows else None


def execute(sql: str, **params: Any) -> None:
    with get_engine().begin() as conn:
        conn.execute(text(sql), params)


# --- Reading the schedule -------------------------------------------------

def free_slots(day: date) -> list[Row]:
    """Every (slot, technician) pair with no active booking, in time order."""
    return fetch_all(
        f"""SELECT s.slot, t.id AS technician_id, t.name AS technician
            FROM technicians t CROSS JOIN unnest(CAST(:slots AS text[])) AS s(slot)
            WHERE NOT EXISTS (
                SELECT 1 FROM schedule
                WHERE technician_id = t.id AND visit_date = :day AND slot = s.slot AND {ACTIVE})
            ORDER BY s.slot, t.id""",
        slots=list(config.SLOTS), day=day)


def free_slot_names(day: date) -> list[str]:
    return sorted({row["slot"] for row in free_slots(day)})


def nearest_slots(wanted: str, free: Sequence[str]) -> list[str]:
    """Free slots ordered by how close they are to the wanted one."""
    position = config.SLOTS.index
    return sorted(free, key=lambda slot: (abs(position(slot) - position(wanted)), slot))


def schedule_by_technician(day: date) -> list[Row]:
    return fetch_all(
        """SELECT t.name AS technician, s.slot, c.name AS customer, v.appliance,
                  s.status, s.visit_id, s.technician_id
           FROM schedule s
           JOIN technicians t ON t.id = s.technician_id
           JOIN visits v ON v.id = s.visit_id
           JOIN customers c ON c.id = v.customer_id
           WHERE s.visit_date = :day AND s.status IN ('held', 'confirmed')
           ORDER BY t.id, s.slot""", day=day)


def active_slot(visit_id: int) -> Row | None:
    return fetch_one(f"SELECT * FROM schedule WHERE visit_id = :id AND {ACTIVE}", id=visit_id)


# --- Changing the schedule ------------------------------------------------

def book_slot(visit_id: int, slot: str, technician_id: int | None = None,
              status: str = "confirmed") -> Row:
    """Give a visit a slot. If it already has another one, swap them in ONE transaction.

    If the new slot is full, SlotTaken is raised, the transaction rolls back
    and the old slot is untouched.
    """
    day = _visit_date(visit_id)
    try:
        with get_engine().begin() as conn:
            # Two requests for the same visit wait for each other here.
            conn.execute(text("SELECT id FROM visits WHERE id = :id FOR UPDATE"), {"id": visit_id})
            row = _keep_current(conn, visit_id, slot, technician_id, status)
            if row is None:
                _release(conn, visit_id)
                row = _insert_first_free(conn, visit_id, day, slot, technician_id, status)
            if status == "confirmed":
                conn.execute(text("UPDATE visits SET status = 'confirmed' WHERE id = :id"), {"id": visit_id})
            return row
    except _NoFreeTechnician:
        raise SlotTaken(slot, nearest_slots(slot, free_slot_names(day))) from None
    except OperationalError as error:
        # Two visits swapping into each other's slots: PostgreSQL stops one of them.
        if isinstance(error.orig, psycopg.errors.DeadlockDetected):
            raise SlotTaken(slot, nearest_slots(slot, free_slot_names(day))) from None
        raise


def release_slot(visit_id: int, visit_status: str) -> Row | None:
    """Free the visit's slot and return what was freed, so it can be refilled."""
    with get_engine().begin() as conn:
        freed = _release(conn, visit_id)
        conn.execute(text("UPDATE visits SET status = :status WHERE id = :id"),
                     {"status": visit_status, "id": visit_id})
        return freed


def hold_for_waiting(waiting_id: int, slot: str, technician_id: int, day: date) -> int:
    """Create a visit for a waiting customer and hold the slot until they confirm."""
    try:
        with get_engine().begin() as conn:
            visit_id = conn.execute(text(
                """INSERT INTO visits (customer_id, visit_date, appliance, problem, status)
                   SELECT customer_id, :day, appliance, problem, 'offered'
                   FROM waiting_list WHERE id = :id RETURNING id"""),
                {"day": day, "id": waiting_id}).scalar_one()
            _insert(conn, visit_id, day, slot, technician_id, "held")
            conn.execute(text("UPDATE waiting_list SET status = 'offered' WHERE id = :id"), {"id": waiting_id})
            return visit_id
    except IntegrityError as error:
        if isinstance(error.orig, psycopg.errors.UniqueViolation):
            raise SlotTaken(slot, nearest_slots(slot, free_slot_names(day))) from None
        raise


def unconfirm(visit_id: int) -> None:
    """Keep the slot but stop treating the visit as confirmed."""
    with get_engine().begin() as conn:
        conn.execute(text(f"UPDATE schedule SET status = 'held', updated_at = now() WHERE visit_id = :id AND {ACTIVE}"),
                     {"id": visit_id})
        conn.execute(text("UPDATE visits SET status = 'booked' WHERE id = :id"), {"id": visit_id})


def set_do_not_call(customer_id: int) -> None:
    execute("UPDATE customers SET do_not_call = TRUE, do_not_call_at = now() WHERE id = :id", id=customer_id)


class _NoFreeTechnician(Exception):
    pass


def _visit_date(visit_id: int) -> date:
    visit = fetch_one("SELECT visit_date FROM visits WHERE id = :id", id=visit_id)
    if visit is None:
        raise ValueError(f"Visit {visit_id} does not exist")
    return visit["visit_date"]


def _keep_current(conn: Connection, visit_id: int, slot: str,
                  technician_id: int | None, status: str) -> Row | None:
    """If the visit already has this slot, only its status changes."""
    row = conn.execute(text(
        f"""UPDATE schedule SET status = :status, updated_at = now()
            WHERE visit_id = :visit AND slot = :slot AND {ACTIVE}
              AND technician_id = COALESCE(CAST(:tech AS int), technician_id)
            RETURNING *"""),
        {"status": status, "visit": visit_id, "slot": slot, "tech": technician_id}).mappings().first()
    return dict(row) if row else None


def _insert_first_free(conn: Connection, visit_id: int, day: date, slot: str,
                       technician_id: int | None, status: str) -> Row:
    """Try technicians in order. The unique index, not a prior check, decides who wins."""
    technicians = [technician_id] if technician_id else list(
        conn.execute(text("SELECT id FROM technicians ORDER BY id")).scalars())
    for candidate in technicians:
        try:
            with conn.begin_nested():  # a savepoint, so one full technician does not end the transaction
                return _insert(conn, visit_id, day, slot, candidate, status)
        except IntegrityError as error:
            if not isinstance(error.orig, psycopg.errors.UniqueViolation):
                raise
    raise _NoFreeTechnician


def _insert(conn: Connection, visit_id: int, day: date, slot: str, technician_id: int, status: str) -> Row:
    return dict(conn.execute(text(
        """INSERT INTO schedule (technician_id, visit_id, visit_date, slot, status)
           VALUES (:tech, :visit, :day, :slot, :status) RETURNING *"""),
        {"tech": technician_id, "visit": visit_id, "day": day, "slot": slot, "status": status}).mappings().one())


def _release(conn: Connection, visit_id: int) -> Row | None:
    row = conn.execute(text(
        f"""UPDATE schedule SET status = 'released', updated_at = now()
            WHERE visit_id = :id AND {ACTIVE} RETURNING *"""), {"id": visit_id}).mappings().first()
    return dict(row) if row else None
