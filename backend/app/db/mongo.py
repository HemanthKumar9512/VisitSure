"""MongoDB access: nested records whose shape changes from call to call."""
from typing import Any

from pymongo import MongoClient
from pymongo.database import Database

from app import config

COLLECTIONS = ("call_transcripts", "extractions", "decision_logs", "human_cases")

client: MongoClient = MongoClient(config.MONGODB_URL, serverSelectionTimeoutMS=5000, tz_aware=True)


def database() -> Database:
    return client[config.MONGODB_DB]


def save(collection: str, document: dict[str, Any]) -> str:
    result = database()[collection].insert_one({**document, "created_at": config.now()})
    return str(result.inserted_id)


def clear() -> None:
    for name in COLLECTIONS:
        database()[name].delete_many({})
