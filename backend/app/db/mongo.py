"""MongoDB access: nested records whose shape changes from call to call."""
from typing import Any

from pymongo import MongoClient
from pymongo.database import Database

from app import config

COLLECTIONS = ("call_transcripts", "extractions", "decision_logs", "human_cases")

client: MongoClient = MongoClient(config.MONGODB_URL, serverSelectionTimeoutMS=5000, tz_aware=True)


def database() -> Database:
    return client[config.MONGODB_DB + ("_live" if config.workspace.get() == "live" else "")]


def save(collection: str, document: dict[str, Any]) -> str:
    result = database()[collection].insert_one({**document, "created_at": config.now()})
    return str(result.inserted_id)


def clear() -> None:
    for name in COLLECTIONS:
        database()[name].delete_many({})


def start_transcript(state: dict[str, Any]) -> None:
    save("call_transcripts", {key: state.get(key) for key in
                              ("call_id", "customer_id", "customer_name", "visit_id", "waiting_id")} | {"turns": []})


def add_turn(call_id: str, speaker: str, text: str, kind: str = "speech") -> None:
    """One transcript document per call; every turn is pushed into its `turns` list."""
    turn = {"speaker": speaker, "kind": kind, "text": text, "at": config.now()}
    database().call_transcripts.update_one({"call_id": call_id}, {"$push": {"turns": turn}})


def log_decision(state: dict[str, Any], decision: dict[str, Any], agent: str = "decision_agent") -> str:
    """Save what was decided, the one-line reason and the evidence behind it."""
    return save("decision_logs", {
        "call_id": state.get("call_id"), "customer_id": state.get("customer_id"),
        "customer_name": state.get("customer_name"), "visit_id": state.get("visit_id"), "agent": agent,
        "customer_said": state.get("turn"), "extraction": state.get("extraction"), **decision})


def open_case(state: dict[str, Any], kind: str, reason: str, *, urgent: bool = False, may_call: bool = True) -> str:
    """Put a case in the human queue. Priority 1 is shown before priority 2."""
    return save("human_cases", {
        "call_id": state.get("call_id"), "customer_id": state.get("customer_id"),
        "customer_name": state.get("customer_name"), "visit_id": state.get("visit_id"),
        "kind": kind, "reason": reason, "priority": 1 if urgent else 2, "may_call": may_call,
        "customer_said": state.get("turn"), "status": "open"})


def open_cases() -> list[dict[str, Any]]:
    return list(database().human_cases.find({"status": "open"}).sort([("priority", 1), ("created_at", 1)]))
