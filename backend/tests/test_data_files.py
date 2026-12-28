"""The JSONL files must match the JSON format the agent really uses."""
import json

from app import config
from app.schemas import Extraction


def read(name: str) -> list[dict]:
    return [json.loads(line) for line in (config.ROOT / "data" / name).read_text(encoding="utf-8").splitlines()]


def is_valid(data: dict) -> bool:
    return Extraction.model_validate(data).model_dump() == data  # also proves missing_fields is right


def test_training_samples() -> None:
    samples = read("training_samples.jsonl")
    assert len(samples) == 10
    assert all(is_valid(json.loads(s["messages"][-1]["content"])) for s in samples)


def test_eval_set_is_valid_and_separate() -> None:
    rows, samples = read("eval_set.jsonl"), read("training_samples.jsonl")
    assert len({r["text"] for r in rows}) == 40
    assert all(is_valid(r["expected"]) for r in rows)
    assert not any(r["text"] in s["messages"][1]["content"] for r in rows for s in samples)
