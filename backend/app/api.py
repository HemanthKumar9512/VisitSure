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

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import accounts, bookings, calls, config, day
from app.db import live, mongo, postgres
from app.db.seed import reset
from app.scenarios import SCENARIOS, play

Workspace = Literal["live", "demo"]
busy = threading.Lock()               # one simulation or manual step at a time
live_busy = threading.Lock()          # the same for calls to real customers, so a simulation never blocks them
listeners: set[asyncio.Queue] = set()
loop: asyncio.AbstractEventLoop | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global loop
    loop = asyncio.get_running_loop()
    calls.on_event = publish
    bookings.on_change = lambda: publish({"type": "booking", "workspace": "live"})
    live.setup()
    load_todays_demo()
    yield


app = FastAPI(title="VisitSure", lifespan=lifespan)
app.include_router(accounts.router)
app.include_router(bookings.router)
team = APIRouter(prefix="/api", dependencies=[Depends(accounts.team_member)])  # everything below is for the team


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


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
    event = {"workspace": config.workspace.get(), **event}
    if loop and not loop.is_closed():
        loop.call_soon_threadsafe(lambda: [queue.put_nowait(event) for queue in listeners])


@team.get("/events")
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

@team.get("/state")
def state(workspace: Workspace = "demo") -> dict[str, Any]:
    """Everything the control room shows, for real customers or for the simulation."""
    if workspace == "demo":
        load_todays_demo()
    with config.use_workspace(workspace):
        return _state(workspace)


def _state(workspace: Workspace) -> dict[str, Any]:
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
               WHERE v.status IN ('booked', 'offered') AND s.visit_date = :day AND NOT c.do_not_call
               ORDER BY w.id NULLS LAST, v.id""", day=config.tomorrow()),
        "waiting": postgres.fetch_all("""SELECT w.id, c.name, w.appliance, w.priority, w.preferred_slots, w.status
                                         FROM waiting_list w JOIN customers c ON c.id = w.customer_id
                                         ORDER BY w.priority, w.joined_at"""),
        "cases": [{"id": str(case.pop("_id")), **case} for case in mongo.open_cases()],
        "calls": recent,
        "decisions": list(db.decision_logs.find({}, {"_id": 0}).sort("created_at", -1).limit(12)),
        "impact": day.impact(),
        "running": workspace == "demo" and busy.locked(),
    })


@team.get("/calls/{call_id}")
def call_detail(call_id: str, workspace: Workspace = "demo") -> dict[str, Any]:
    """Transcript, JSON and decisions of one call: the evidence behind the 'Why?' panel."""
    with config.use_workspace(workspace):
        db = mongo.database()
        transcript = db.call_transcripts.find_one({"call_id": call_id}, {"_id": 0})
        if transcript is None:
            raise HTTPException(404, "Call not found")
        return jsonable_encoder({
            **transcript, "waiting_for": calls.paused_at(call_id),
            "decisions": list(db.decision_logs.find({"call_id": call_id}, {"_id": 0}).sort("created_at", 1))})


@team.get("/visits/{visit_id}/why")
def why(visit_id: int, workspace: Workspace = "demo") -> list[dict[str, Any]]:
    """Every decision about one visit, newest first."""
    with config.use_workspace(workspace):
        return jsonable_encoder(list(
            mongo.database().decision_logs.find({"visit_id": visit_id}, {"_id": 0}).sort("created_at", -1)))


@team.get("/scenarios")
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


def exclusive(work: Callable[[], Any], workspace: Workspace = "demo") -> Any:
    """Run one step, or refuse if another call step or a simulation is running."""
    lock = live_busy if workspace == "live" else busy
    if not lock.acquire(blocking=False):
        raise HTTPException(409, "A call step or simulation is already running")
    try:
        with config.use_workspace(workspace):
            return jsonable_encoder(work())
    except calls.CallNotActive:
        raise HTTPException(409, "This call is no longer waiting for the customer") from None
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    finally:
        lock.release()


@team.post("/calls")
def start_call(request: CallRequest, workspace: Workspace = "demo") -> dict[str, Any]:
    def work() -> dict[str, Any]:
        if not postgres.fetch_one("""SELECT 1 FROM visits v JOIN schedule s ON s.visit_id = v.id AND s.status = 'held'
                                     WHERE v.id = :v AND v.customer_id = :c AND v.visit_date = :d
                                       AND v.status IN ('booked', 'offered')""",
                                  v=request.visit_id, c=request.customer_id, d=config.tomorrow()):
            raise ValueError("Only approved visits for tomorrow can be called")
        return calls.start_call(request.customer_id, request.visit_id, request.waiting_id)
    return exclusive(work, workspace)


@team.post("/calls/{call_id}/turns")
def send_turn(call_id: str, request: TurnRequest, workspace: Workspace = "demo") -> dict[str, Any]:
    if request.type != "no_answer" and not request.value.strip():
        raise HTTPException(400, "Say or type something first")
    return exclusive(lambda: calls.send_turn(call_id, request.type, request.value.strip()), workspace)


@team.post("/cases/{case_id}/resolve")
def resolve_case(case_id: str, request: CaseRequest, workspace: Workspace = "demo") -> dict[str, Any]:
    return exclusive(lambda: calls.resolve_case(case_id, request.action, request.note), workspace)


@team.post("/reset")
def reset_data() -> dict[str, str]:
    exclusive(reset)
    publish({"type": "reset"})
    return {"status": "ok"}


# --- Simulations -------------------------------------------------------------
# A simulated call must not run ahead of the voice. After every reply the server waits until the screen
# that started the run says the line was heard. If that screen is closed, a time limit moves it on.

heard: dict[str, int] = {}            # call id -> number of transcript lines already heard
heard_changed = threading.Condition()
stopping = threading.Event()


class Stopped(Exception):
    pass


class HeardRequest(BaseModel):
    lines: int = Field(ge=0)


def wait_until_heard() -> None:
    call = mongo.database().call_transcripts.find_one({}, sort=[("created_at", -1)])
    lines = len(call["turns"])
    letters = sum(len(turn["text"]) for turn in call["turns"][-2:])
    with heard_changed:
        heard_changed.wait_for(lambda: stopping.is_set() or heard.get(call["call_id"], 0) >= lines,
                               timeout=20 + letters / 4)
    if stopping.is_set():
        raise Stopped


@team.post("/calls/{call_id}/heard")
def line_heard(call_id: str, request: HeardRequest) -> dict[str, str]:
    with heard_changed:
        heard[call_id] = request.lines
        heard_changed.notify_all()
    return {"status": "ok"}


@team.post("/run/stop")
def stop_run() -> dict[str, str]:
    with heard_changed:
        stopping.set()
        heard_changed.notify_all()
    return {"status": "stopping"}


def in_background(name: str, work: Callable[[], dict[str, Any]]) -> dict[str, str]:
    if not busy.acquire(blocking=False):
        raise HTTPException(409, "A simulation is already running")
    stopping.clear()
    heard.clear()

    def run() -> None:
        result: dict[str, Any] = {}
        try:
            result = work()
        except Stopped:
            result = {"stopped": True}
        except Exception as error:
            result = {"error": f"{type(error).__name__}: {error}"}
        finally:
            busy.release()
            publish({"type": "run_finished", "name": name, **result})
    publish({"type": "run_started", "name": name})
    threading.Thread(target=run, daemon=True).start()
    return {"status": "started"}


@team.post("/run/day", status_code=202)
def run_day() -> dict[str, str]:
    return in_background("Full day", lambda: {"calls": len(day.run_day(pause=lambda: wait_until_heard()))})


@team.post("/run/case/{number}", status_code=202)
def run_case(number: int) -> dict[str, str]:
    scenario = next((s for s in SCENARIOS if s.number == number), None)
    if scenario is None:
        raise HTTPException(404, "There is no such test case")
    return in_background(f"Case {number}", lambda: {
        "checks": scenario.check(play(scenario, pause=lambda: wait_until_heard()))})


@team.post("/double-book")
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
    with postgres.get_engine().begin() as conn:
        rows = conn.execute(postgres.text(
            """INSERT INTO visits (customer_id, visit_date, appliance)
               VALUES (1, :d, 'Double-booking test'), (2, :d, 'Double-booking test') RETURNING id"""), {"d": date})
        return [dict(row) for row in rows.mappings()]


app.include_router(team)

# When the frontend has been built, as in the Docker image, one server gives out both the page and the API.
DIST = config.ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True))
