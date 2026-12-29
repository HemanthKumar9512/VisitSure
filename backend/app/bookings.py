"""Real bookings. A customer asks for a slot, the team approves it, and the agent calls the day before."""
from collections.abc import Callable
from datetime import date, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text

from app import accounts, config, safety
from app.db import postgres
from app.db.postgres import SlotTaken

MAX_OPEN_BOOKINGS = 5
OPEN = ("requested", "booked", "confirmed", "unconfirmed")
on_change: Callable[[], None] = lambda: None  # the API replaces this to update the team's screen

router = APIRouter(prefix="/api")
Customer = Annotated[dict[str, Any], Depends(accounts.customer)]
Team = Annotated[dict[str, Any], Depends(accounts.team_member)]


# --- What the database does ------------------------------------------------------

def availability() -> list[dict[str, Any]]:
    """Free technicians for every slot of the coming days."""
    rows = postgres.fetch_all(
        """SELECT d.day::date AS day, x.slot, (SELECT count(*) FROM technicians) - count(s.id) AS free
           FROM generate_series(CAST(:first AS date), CAST(:last AS date), interval '1 day') AS d(day)
           CROSS JOIN unnest(CAST(:slots AS text[])) AS x(slot)
           LEFT JOIN schedule s ON s.visit_date = d.day::date AND s.slot = x.slot AND s.status IN ('held', 'confirmed')
           GROUP BY d.day, x.slot ORDER BY d.day, x.slot""",
        first=config.tomorrow(), last=last_day(), slots=list(config.SLOTS))
    days: dict[date, dict[str, int]] = {}
    for row in rows:
        days.setdefault(row["day"], {})[row["slot"]] = row["free"]
    return [{"date": day, "free": free} for day, free in days.items()]


def last_day() -> date:
    return config.tomorrow() + timedelta(days=config.BOOKING_DAYS - 1)


def visits(where: str, **params: Any) -> list[dict[str, Any]]:
    """Visits with their slot. A cancelled visit shows the slot it had last."""
    rows = postgres.fetch_all(
        f"""SELECT v.id, v.visit_date AS date, v.appliance, v.problem, v.landmark, v.status, v.review_note, v.created_at,
                   s.slot, s.technician_id, t.name AS technician, c.name AS customer, c.phone, c.language
            FROM visits v JOIN customers c ON c.id = v.customer_id
            LEFT JOIN LATERAL (SELECT * FROM schedule WHERE visit_id = v.id
                               ORDER BY status = 'released', id DESC LIMIT 1) s ON TRUE
            LEFT JOIN technicians t ON t.id = s.technician_id
            WHERE {where} ORDER BY v.visit_date, s.slot, v.id""", **params)
    return [{**row, "danger": safety.danger_in(row["problem"] or "")} for row in rows]


def create(customer_id: int, form: "BookingForm", status: str) -> int:
    """The visit and its slot are saved together. The unique index decides if two people want the same place."""
    try:
        with postgres.get_engine().begin() as conn:
            # Requests from one customer wait here, so the limit cannot be passed by clicking quickly.
            conn.execute(text("SELECT id FROM customers WHERE id = :id FOR UPDATE"), {"id": customer_id})
            count = conn.execute(text("""SELECT count(*) FROM visits WHERE customer_id = :id AND status = ANY(:open)
                                         AND visit_date >= :first"""),
                                 {"id": customer_id, "open": list(OPEN), "first": config.tomorrow()}).scalar_one()
            if count >= MAX_OPEN_BOOKINGS:
                raise HTTPException(409, f"You already have {MAX_OPEN_BOOKINGS} open bookings. Cancel one to book another.")
            visit_id = conn.execute(
                text("""INSERT INTO visits (customer_id, visit_date, appliance, problem, landmark, status)
                        VALUES (:c, :d, :a, :p, :l, :s) RETURNING id"""),
                {"c": customer_id, "d": form.date, "a": form.appliance, "p": form.problem, "l": form.landmark,
                 "s": status}).scalar_one()
            postgres._insert_first_free(conn, visit_id, form.date, form.slot, None, "held")
            return visit_id
    except postgres._NoFreeTechnician:
        raise SlotTaken(form.slot, postgres.free_slot_names(form.date)) from None


def change(visit_id: int, allowed: tuple[str, ...], status: str, *, customer_id: int | None = None,
           note: str | None = None, move_to: "Move | None" = None) -> None:
    """One transaction for approve, reject, cancel and move. It fails if someone else changed the visit first."""
    try:
        with postgres.get_engine().begin() as conn:
            changed = conn.execute(
                text("""UPDATE visits SET status = :status, review_note = :note, visit_date = COALESCE(:day, visit_date)
                        WHERE id = :id AND status = ANY(:allowed) AND visit_date > :today
                          AND (CAST(:customer AS int) IS NULL OR customer_id = :customer) RETURNING id"""),
                {"status": status, "note": note, "day": move_to.date if move_to else None, "id": visit_id,
                 "allowed": list(allowed), "today": config.now().date(), "customer": customer_id}).first()
            if changed is None:
                raise HTTPException(409, "This booking can no longer be changed. Refresh to see its present state.")
            if move_to or status in ("cancelled", "rejected"):
                postgres._release(conn, visit_id)
            if move_to:
                postgres._insert_first_free(conn, visit_id, move_to.date, move_to.slot, move_to.technician_id, "held")
    except postgres._NoFreeTechnician:
        raise SlotTaken(move_to.slot, postgres.free_slot_names(move_to.date)) from None


# --- Requests ------------------------------------------------------------------------

class SlotChoice(BaseModel):
    date: date
    slot: Literal["09-11", "11-13", "14-16", "16-18"]

    @field_validator("date")
    @classmethod
    def check_date(cls, value: date) -> date:
        if not config.tomorrow() <= value <= last_day():
            raise ValueError(f"Choose a day in the next {config.BOOKING_DAYS} days")
        return value


class Move(SlotChoice):
    technician_id: int | None = None


class BookingForm(SlotChoice):
    appliance: Literal[config.APPLIANCES]
    problem: str = Field(max_length=300)
    landmark: str = Field(max_length=120)

    @field_validator("problem", "landmark")
    @classmethod
    def check_text(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("Describe the problem and a landmark near the address")
        return value.strip()


class TeamBooking(BookingForm):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(max_length=20)
    language: Literal["en", "hi"] = "en"
    _phone = field_validator("phone")(accounts.clean_phone)


class Review(BaseModel):
    note: str = Field("", max_length=200)


def live(work: Callable[[], Any]) -> Any:
    """Run in the live workspace, and turn a full slot into a clear answer."""
    with config.use_workspace("live"):
        try:
            return jsonable_encoder(work())
        except SlotTaken:
            raise HTTPException(409, "Someone just took that slot. Please choose another one.") from None


def live_change(work: Callable[[], Any]) -> dict[str, str]:
    live(work)
    on_change()
    return {"status": "ok"}


@router.get("/availability")
def get_availability(user: Annotated[dict[str, Any], Depends(accounts.current_user)]) -> dict[str, Any]:
    return live(lambda: {"days": availability(), "slots": config.SLOTS, "appliances": config.APPLIANCES})


# Customers see and change only their own visits.

@router.get("/my/bookings")
def my_bookings(user: Customer) -> list[dict[str, Any]]:
    return live(lambda: visits("v.customer_id = :id", id=user["customer_id"]))


@router.post("/my/bookings", status_code=201)
def book(form: BookingForm, user: Customer) -> dict[str, str]:
    return live_change(lambda: create(user["customer_id"], form, "requested"))


@router.post("/my/bookings/{visit_id}/cancel")
def cancel(visit_id: int, user: Customer) -> dict[str, str]:
    return live_change(lambda: change(visit_id, OPEN, "cancelled", customer_id=user["customer_id"]))


@router.post("/my/bookings/{visit_id}/move")
def move(visit_id: int, to: SlotChoice, user: Customer) -> dict[str, str]:
    """A new time needs a new approval."""
    return live_change(lambda: change(visit_id, OPEN, "requested", customer_id=user["customer_id"],
                                      move_to=Move(date=to.date, slot=to.slot)))


# The team sees and changes everything.

@router.get("/team/bookings")
def team_bookings(user: Team) -> dict[str, Any]:
    return live(lambda: {
        "bookings": visits("v.visit_date >= :today", today=config.now().date()),
        "technicians": postgres.fetch_all("SELECT id, name FROM technicians ORDER BY id"), "tomorrow": config.tomorrow()})


@router.post("/team/bookings", status_code=201)
def add_booking(form: TeamBooking, user: Team) -> dict[str, str]:
    """For customers who phone in. They are found by phone number, and no approval is needed."""
    def work() -> None:
        person = postgres.fetch_one("SELECT id FROM customers WHERE phone = :p", p=form.phone)
        if person is None:
            postgres.execute("""INSERT INTO customers (name, phone, language) VALUES (:n, :p, :l)
                                ON CONFLICT (phone) DO NOTHING""", n=form.name.strip(), p=form.phone, l=form.language)
            person = postgres.fetch_one("SELECT id FROM customers WHERE phone = :p", p=form.phone)
        create(person["id"], form, "booked")
    return live_change(work)


@router.post("/team/bookings/{visit_id}/approve")
def approve(visit_id: int, review: Review, user: Team) -> dict[str, str]:
    return live_change(lambda: change(visit_id, ("requested",), "booked", note=review.note.strip() or None))


@router.post("/team/bookings/{visit_id}/reject")
def reject(visit_id: int, review: Review, user: Team) -> dict[str, str]:
    return live_change(lambda: change(visit_id, OPEN, "rejected", note=review.note.strip() or None))


@router.post("/team/bookings/{visit_id}/move")
def team_move(visit_id: int, to: Move, user: Team) -> dict[str, str]:
    return live_change(lambda: change(visit_id, OPEN, "booked", move_to=to))
