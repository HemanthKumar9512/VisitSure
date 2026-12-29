"""Settings from .env, plus the few constants every module shares."""
import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://visitsure:visitsure@127.0.0.1:5433/visitsure")
MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://127.0.0.1:27018")
MONGODB_DB = os.getenv("MONGODB_DB", "visitsure")

IST = ZoneInfo("Asia/Kolkata")
SLOTS = ("09-11", "11-13", "14-16", "16-18")

APPLIANCES = ("Washing machine", "Refrigerator", "Water purifier", "Air conditioner", "Microwave", "Geyser",
              "Dishwasher", "Television", "Mixer grinder", "Chimney")
BOOKING_DAYS = 7  # customers can book from tomorrow up to this many days ahead

# "live" holds real accounts and bookings. "demo" is the simulation, which can be reset at any time.
# Each has its own PostgreSQL schema and MongoDB database, so a simulation never touches a real booking.
workspace: ContextVar[str] = ContextVar("workspace", default="demo")


@contextmanager
def use_workspace(name: str) -> Iterator[None]:
    token = workspace.set(name)
    try:
        yield
    finally:
        workspace.reset(token)


def now() -> datetime:
    return datetime.now(IST)


def tomorrow() -> date:
    return now().date() + timedelta(days=1)
