"""Run the 8 required cases with the real model and write docs/TEST_RESULTS.md.

Run from backend/:  python -m scripts.run_scenarios [case numbers]
Every case resets the demo data first.
"""
import json
import os
import sys
from typing import Any

from langsmith import traceable

from app import config
from app.db import mongo, postgres
from app.scenarios import SCENARIOS, Run, Scenario, play

RESULTS = config.ROOT / "docs" / "TEST_RESULTS.md"


def database_effect(run: Run) -> list[str]:
    visit = postgres.fetch_one("SELECT status, problem, landmark FROM visits WHERE id = :id", id=run.last["visit_id"])
    responses = postgres.fetch_all("SELECT kind, value, attempt FROM call_responses WHERE call_id = :id ORDER BY id",
                                   id=run.call_id)
    before, after = run.slots[0], run.slots[-1]
    show = lambda row: f"{row['slot']} with technician {row['technician_id']} ({row['status']})" if row else "no active slot"
    lines = ["`call_responses`: " + "; ".join(
                 f"{r['kind']} {r['value']!r}" if r["value"] else f"{r['kind']} (attempt {r['attempt']})" for r in responses),
             f"`schedule`: {show(before)} → {show(after)}",
             f"`visits`: status `{visit['status']}`, problem {visit['problem']!r}, landmark {visit['landmark']!r}"]
    for case in mongo.database().human_cases.find({"call_id": run.call_id}):
        lines.append(f"`human_cases`: {case['kind']}, priority {case['priority']}, may_call {case['may_call']}")
    if run.last["next_calls"]:
        held = postgres.fetch_one("""SELECT c.name, s.slot, s.status FROM schedule s JOIN visits v ON v.id = s.visit_id
                                     JOIN customers c ON c.id = v.customer_id WHERE s.visit_id = :id""",
                                  id=run.last["next_calls"][0]["visit_id"])
        lines.append(f"Waiting list: {held['slot']} is `{held['status']}` for {held['name']} until they confirm")
    return lines


def report(scenario: Scenario, run: Run, checks: dict[str, bool]) -> str:
    db = mongo.database()
    turns = db.call_transcripts.find_one({"call_id": run.call_id})["turns"]
    decisions = list(db.decision_logs.find({"call_id": run.call_id}).sort("created_at", 1))
    extractions = list(db.extractions.find({"call_id": run.call_id}).sort("created_at", 1))
    said = [f"key {v}" if k == "key" else "no answer" if k == "no_answer" else f"“{v}”" for k, v in scenario.turns]
    parts = [f"## Case {scenario.number}: {scenario.title} — {'PASS' if all(checks.values()) else 'FAIL'}",
             f"**Input:** {', then '.join(said)}", "**Conversation**", ""]
    for turn in turns:
        text = turn["text"] or "(no answer)"
        parts.append(f"- {'Agent' if turn['speaker'] == 'agent' else 'Customer'}: "
                     f"{'presses ' + text if turn['kind'] == 'key' else text}")
    if extractions:
        parts += ["", "**Extracted JSON**", "", "```json"]
        parts += [json.dumps(e["json"], ensure_ascii=False) for e in extractions] + ["```"]
    parts += ["", "**Decisions and reasons**", ""]
    parts += [f"- `{d['action']}` ({d['code']}): {d['reason']}" for d in decisions]
    parts += ["", "**Database effect**", ""] + [f"- {line}" for line in database_effect(run)]
    parts += ["", "**Checks**", ""] + [f"- {'pass' if ok else 'FAIL'}: {name}" for name, ok in checks.items()]
    return "\n".join(parts) + "\n"


def run_one(scenario: Scenario) -> tuple[str, bool]:
    # One parent trace per call, so LangSmith shows the whole conversation together.
    traced_play = traceable(name=f"Case {scenario.number}: {scenario.title}", tags=["test-case"])(play_summary)
    holder: dict[str, Any] = {}
    traced_play(scenario.number, holder)
    run: Run = holder["run"]
    checks = scenario.check(run)
    print(f"Case {scenario.number} {'PASS' if all(checks.values()) else 'FAIL'}  {scenario.title}", flush=True)
    for name, ok in checks.items():
        if not ok:
            print(f"    failed: {name}\n    replies: {[r['reply'] for r in run.results]}\n    JSON: {[r['extraction'] for r in run.results]}")
    return report(scenario, run, checks), all(checks.values())


def play_summary(number: int, holder: dict[str, Any]) -> dict[str, Any]:
    run = holder["run"] = play(next(s for s in SCENARIOS if s.number == number))
    return {"call_id": run.call_id, "status": run.last["status"], "decision": run.last["decision"]}


def main() -> None:
    wanted = {int(n) for n in sys.argv[1:]}
    chosen = [s for s in SCENARIOS if not wanted or s.number in wanted]
    results = [run_one(s) for s in chosen]
    passed = sum(ok for _, ok in results)
    print(f"{passed}/{len(chosen)} passed")
    if not wanted:  # only a complete run may replace the report
        header = (f"# Results for the 8 test cases\n\nReal-model run on {config.now():%d %B %Y, %H:%M} IST with "
                  f"`{os.getenv('LLM_MODEL')}`. **{passed} of {len(chosen)} passed.**\n\n"
                  "Written by `python -m scripts.run_scenarios`; nothing here is edited by hand. The same cases also run "
                  "with a fake model in `backend/tests/test_scenarios.py`. All customers are made up.\n\n")
        RESULTS.write_text(header + "\n".join(text for text, _ in results), encoding="utf-8")
    sys.exit(0 if passed == len(chosen) else 1)


if __name__ == "__main__":
    main()
