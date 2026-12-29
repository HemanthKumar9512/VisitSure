"""HTTP API for the control room. Start from backend/:  uvicorn app.api:app"""
import asyncio
import json
import threading
import time
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import calls, config, day
from app.db import mongo, postgres
from app.db.seed import reset
from app.scenarios import SCENARIOS, play

PAUSE_SECONDS = 1.6
busy = threading.Lock()               # one simulation or manual step at a time
listeners: set[asyncio.Queue] = set()
loop: asyncio.AbstractEventLoop | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global loop
    loop = asyncio.get_running_loop()
    calls.on_event = publish
    load_todays_demo()
    yield


app = FastAPI(title="VisitSure", lifespan=lifespan)


def load_todays_demo() -> None:
    """The demo schedule is always for tomorrow. On a new day the old one is replaced."""
    if not busy.acquire(blocking=False):
        return  # a call or simulation is running, so leave its data alone
    try:
        exists = postgres.fetch_one("SELECT to_regclass('schedule') AS t")["t"] is not None
        if not exists or not postgres.fetch_one("SELECT 1 FROM schedule WHERE visit_date >= :d", d=config.tomorrow()):
            reset()
    finally:
        busy.release()


# --- Live updates -----------------------------------------------------------

def publish(event: dict[str, Any]) -> None:
    """Called from worker threads, so the event is handed to the server's own loop."""
    if loop and not loop.is_closed():
        loop.call_soon_threadsafe(lambda: [queue.put_nowait(event) for queue in listeners])


@app.get("/api/events")
async def events() -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        queue: asyncio.Queue = asyncio.Queue()
        listeners.add(queue)
        try:
            yield ": connected\n\n"
            while True:
                try:
                    yield f"data: {json.dumps(await asyncio.wait_for(queue.get(), 15))}\n\n"
                except TimeoutError:
                    yield ": still here\n\n"  # stops proxies from closing a quiet connection
        finally:
            listeners.discard(queue)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


# --- Reading ----------------------------------------------------------------

@app.get("/api/state")
def state() -> dict[str, Any]:
    """Everything the main screen shows."""
    load_todays_demo()
    db = mongo.database()
    recent = list(db.call_transcripts.find({}, {"turns": 0, "_id": 0}).sort("created_at", -1).limit(30))
    return jsonable_encoder({
        "date": config.tomorrow(),
        "slots": config.SLOTS,
        "technicians": postgres.fetch_all("SELECT id, name FROM technicians ORDER BY id"),
        "bookings": postgres.schedule_by_technician(config.tomorrow()),
        "to_call": postgres.fetch_all(
            """SELECT v.id AS visit_id, c.id AS customer_id, c.name, c.language, c.do_not_call, v.appliance,
                      s.slot, w.id AS waiting_id
               FROM visits v JOIN customers c ON c.id = v.customer_id
               JOIN schedule s ON s.visit_id = v.id AND s.status = 'held'
               LEFT JOIN waiting_list w ON w.customer_id = c.id
               WHERE v.status IN ('booked', 'offered') ORDER BY w.id NULLS LAST, v.id"""),
        "waiting": postgres.fetch_all("""SELECT w.id, c.name, w.appliance, w.priority, w.preferred_slots, w.status
                                         FROM waiting_list w JOIN customers c ON c.id = w.customer_id
                                         ORDER BY w.priority, w.joined_at"""),
        "cases": [{"id": str(case.pop("_id")), **case} for case in mongo.open_cases()],
        "calls": recent,
        "decisions": list(db.decision_logs.find({}, {"_id": 0}).sort("created_at", -1).limit(12)),
        "impact": day.impact(),
        "running": busy.locked(),
    })


@app.get("/api/calls/{call_id}")
def call_detail(call_id: str) -> dict[str, Any]:
    """Transcript, JSON and decisions of one call: the evidence behind the 'Why?' panel."""
    db = mongo.database()
    transcript = db.call_transcripts.find_one({"call_id": call_id}, {"_id": 0})
    if transcript is None:
        raise HTTPException(404, "Call not found")
    return jsonable_encoder({
        **transcript, "waiting_for": calls.paused_at(call_id),
        "decisions": list(db.decision_logs.find({"call_id": call_id}, {"_id": 0}).sort("created_at", 1))})


@app.get("/api/visits/{visit_id}/why")
def why(visit_id: int) -> list[dict[str, Any]]:
    """Every decision about one visit, newest first."""
    return jsonable_encoder(list(
        mongo.database().decision_logs.find({"visit_id": visit_id}, {"_id": 0}).sort("created_at", -1)))


@app.get("/api/scenarios")
def scenarios() -> list[dict[str, Any]]:
    return [{"number": s.number, "title": s.title} for s in SCENARIOS]


# --- Acting -----------------------------------------------------------------

class CallRequest(BaseModel):
    customer_id: int
    visit_id: int
    waiting_id: int | None = None


class TurnRequest(BaseModel):
    type: Literal["key", "speech", "no_answer"]
    value: str = Field("", max_length=500)


class CaseRequest(BaseModel):
    action: Literal["keep", "release", "answered"]
    note: str = Field("", max_length=300)


def exclusive(work: Callable[[], Any]) -> Any:
    """Run one step, or refuse if a simulation is running."""
    if not busy.acquire(blocking=False):
        raise HTTPException(409, "A call step or simulation is already running")
    try:
        return jsonable_encoder(work())
    except calls.CallNotActive:
        raise HTTPException(409, "This call is no longer waiting for the customer") from None
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    finally:
        busy.release()


@app.post("/api/calls")
def start_call(request: CallRequest) -> dict[str, Any]:
    return exclusive(lambda: calls.start_call(request.customer_id, request.visit_id, request.waiting_id))


@app.post("/api/calls/{call_id}/turns")
def send_turn(call_id: str, request: TurnRequest) -> dict[str, Any]:
    if request.type != "no_answer" and not request.value.strip():
        raise HTTPException(400, "Say or type something first")
    return exclusive(lambda: calls.send_turn(call_id, request.type, request.value.strip()))


@app.post("/api/cases/{case_id}/resolve")
def resolve_case(case_id: str, request: CaseRequest) -> dict[str, Any]:
    return exclusive(lambda: calls.resolve_case(case_id, request.action, request.note))


@app.post("/api/reset")
def reset_data() -> dict[str, str]:
    exclusive(reset)
    publish({"type": "reset"})
    return {"status": "ok"}


def in_background(name: str, work: Callable[[], dict[str, Any]]) -> dict[str, str]:
    if not busy.acquire(blocking=False):
        raise HTTPException(409, "A simulation is already running")

    def run() -> None:
        result: dict[str, Any] = {}
        try:
            result = work()
        except Exception as error:
            result = {"error": f"{type(error).__name__}: {error}"}
        finally:
            busy.release()
            publish({"type": "run_finished", "name": name, **result})
    publish({"type": "run_started", "name": name})
    threading.Thread(target=run, daemon=True).start()
    return {"status": "started"}


@app.post("/api/run/day", status_code=202)
def run_day() -> dict[str, str]:
    def work() -> dict[str, Any]:
        return {"calls": len(day.run_day(pause=lambda: time.sleep(PAUSE_SECONDS)))}
    return in_background("Full day", work)


@app.post("/api/run/case/{number}", status_code=202)
def run_case(number: int) -> dict[str, str]:
    scenario = next((s for s in SCENARIOS if s.number == number), None)
    if scenario is None:
        raise HTTPException(404, "There is no such test case")
    return in_background(f"Case {number}", lambda: {
        "checks": scenario.check(play(scenario, pause=lambda: time.sleep(PAUSE_SECONDS)))})


@app.post("/api/double-book")
def double_book() -> dict[str, Any]:
    return exclusive(race_for_one_slot)


def race_for_one_slot() -> dict[str, Any]:
    """Two real transactions ask for one technician slot at the same moment.

    It uses the day after tomorrow and two temporary visits, so the board does not change.
    """
    date = config.tomorrow() + timedelta(days=1)
    visits = [row["id"] for row in _temporary_visits(date)]
    barrier = threading.Barrier(2)

    def attempt(visit_id: int) -> dict[str, Any]:
        barrier.wait()
        start = time.perf_counter()
        try:
            postgres.book_slot(visit_id, "09-11", technician_id=1)
            outcome = {"accepted": True, "message": "Booked"}
        except postgres.SlotTaken as error:
            outcome = {"accepted": False, "alternatives": error.alternatives,
                       "message": f"This technician is already booked. Free slots: {', '.join(error.alternatives)}."}
        return {"visit_id": visit_id, "ms": round((time.perf_counter() - start) * 1000), **outcome}

    try:
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(attempt, visits))
        rows = postgres.fetch_one("""SELECT count(*) AS n FROM schedule WHERE visit_date = :d AND slot = '09-11'
                                     AND technician_id = 1 AND status = 'confirmed'""", d=date)["n"]
        return {"results": results, "rows_in_database": rows, "index": "one_active_booking_per_technician_slot"}
    finally:
        postgres.execute("DELETE FROM schedule WHERE visit_id = ANY(:ids)", ids=visits)
        postgres.execute("DELETE FROM visits WHERE id = ANY(:ids)", ids=visits)


def _temporary_visits(date: Any) -> list[dict[str, Any]]:
    with postgres.engine.begin() as conn:
        rows = conn.execute(postgres.text(
            """INSERT INTO visits (customer_id, visit_date, appliance)
               VALUES (1, :d, 'Double-booking test'), (2, :d, 'Double-booking test') RETURNING id"""), {"d": date})
        return [dict(row) for row in rows.mappings()]


# When the frontend has been built, as in the Docker image, one server gives out both the page and the API.
DIST = config.ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True))
