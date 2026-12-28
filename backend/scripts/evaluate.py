"""Measure extraction accuracy per field on the 40 labelled replies.

Run from backend/:  python -m scripts.evaluate        (about 5 minutes on the free tier; cached afterwards)
"""
import json
import os
from typing import Any

from app import config, llm, safety
from app.schemas import Extraction

DATA = config.ROOT / "data" / "eval_set.jsonl"
REPORT = config.ROOT / "docs" / "EVALUATION.md"
EXACT = ("language", "intent", "preferred_slot", "slot_is_vague", "is_urgent")
FREE_TEXT = ("problem", "landmark", "question")


def correct(field: str, got: Extraction, row: dict[str, Any]) -> bool:
    """Exact fields must match. Free text must be null when the label is, or else contain an accepted key word."""
    value, wanted = getattr(got, field), row["expected"][field]
    if field in EXACT or value is None or wanted is None:
        return value == wanted
    return any(word in value.lower() for word in row["accept"][field])


def main() -> None:
    rows = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines()]
    right = dict.fromkeys(EXACT + FREE_TEXT, 0)
    mistakes, perfect, danger_total, danger_found = [], 0, 0, 0
    for number, row in enumerate(rows, 1):
        got = llm.extract(row["text"], row["agent_said"])
        wrong = [f for f in right if not correct(f, got, row)]
        for field in right:
            right[field] += field not in wrong
        perfect += not wrong
        mistakes += [(number, row["text"], f, row["expected"][f], getattr(got, f)) for f in wrong]
        if row["expected"]["is_urgent"]:
            danger_total += 1
            danger_found += got.is_urgent or safety.danger_in(row["text"]) is not None
        print(f"{number:>2} {'ok' if not wrong else 'wrong: ' + ', '.join(wrong)}", flush=True)
    total = len(rows)
    lines = [
        "# Extraction accuracy", "",
        f"{total} labelled replies, `{os.getenv('LLM_MODEL')}`, {config.now():%d %B %Y}. "
        "Written by `python -m scripts.evaluate`.", "",
        "| Field | Correct | Accuracy |", "| --- | --- | --- |",
        *[f"| {field} | {count}/{total} | {count / total:.0%} |" for field, count in right.items()],
        f"| **Every field right** | {perfect}/{total} | {perfect / total:.0%} |", "",
        f"Danger caught by the model or the phrase list: **{danger_found} of {danger_total}**.", "",
        "`language`, `intent`, `preferred_slot`, `slot_is_vague` and `is_urgent` must match exactly. `problem`, `landmark` "
        "and `question` count as right when both sides are null, or when the answer contains a key word listed in the data.", "",
        "The set is small. Claude Code drafted the replies, the labels and the prompt, so real calls will be harder than this.", "",
        "## Every mistake", "",
        *(["| # | Reply | Field | Label | Model |", "| --- | --- | --- | --- | --- |",
           *[f"| {n} | {text} | {field} | {want} | {got} |" for n, text, field, want, got in mistakes]] if mistakes else ["None."]), ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"every field right: {perfect}/{total}; danger caught {danger_found}/{danger_total}")


if __name__ == "__main__":
    main()
