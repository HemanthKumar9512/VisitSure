"""Run the full day with the real model. Writes docs/FULL_DAY_RUN.md and docs/DATABASE_PROOF.md.

Run from backend/:  python -m scripts.run_day
"""
import json
import os
from typing import Any

from app import config, day
from app.db import mongo, postgres
from app.db.seed import SCHEMA

DOCS = config.ROOT / "docs"
SCHEDULE_SQL = """SELECT t.name AS technician, s.slot, c.name AS customer, v.appliance, v.landmark, s.status
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v      ON v.id = s.visit_id
JOIN customers c   ON c.id = v.customer_id
WHERE s.visit_date = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
  AND s.status IN ('held', 'confirmed')
ORDER BY t.id, s.slot;"""


def table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "(no rows)"
    head = list(rows[0])
    lines = [head, ["---"] * len(head), *[[str(row[k]) if row[k] is not None else "" for k in head] for row in rows]]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def day_report(finished: list[dict[str, Any]]) -> str:
    logs = list(mongo.database().decision_logs.find().sort("created_at", 1))
    outcome = [{"#": n, "customer": r["customer_name"], "from": "waiting list" if r["waiting_id"] else "booked",
                "result": r["status"], "last reason": r["decision"]["reason"]} for n, r in enumerate(finished, 1)]
    decisions = [{"customer": d.get("customer_name"), "action": d["action"], "reason": d["reason"]} for d in logs]
    return "\n\n".join([
        "# Full-day run", f"Simulation with made-up customers, {config.now():%d %B %Y, %H:%M} IST, model "
        f"`{os.getenv('LLM_MODEL')}`. Written by `python -m scripts.run_day`.",
        "## Calls", table(outcome),
        "## Final schedule", "`held` means a person still has to decide about that visit.",
        table(postgres.fetch_all(SCHEDULE_SQL.rstrip(";"))),
        f"Free slots left: {[(r['slot'], r['technician']) for r in postgres.free_slots(config.tomorrow())] or 'none'}",
        "## Impact (simulation)", table([day.impact()]),
        "## Every decision and its reason", table(decisions)]) + "\n"


def database_report() -> str:
    def show(document: Any) -> str:
        return json.dumps(document, ensure_ascii=False, indent=2, default=str)
    cases = list(mongo.database().human_cases.find({"status": "open"}, {"_id": 0, "customer_name": 1, "kind": 1,
                                                    "priority": 1, "may_call": 1, "reason": 1})
                 .sort([("priority", 1), ("created_at", 1)]))
    return "\n\n".join([
        "# Database proof", f"Real output after the full-day run on {config.now():%d %B %Y, %H:%M} IST.",
        "## PostgreSQL: tomorrow's schedule by technician", f"```sql\n{SCHEDULE_SQL}\n```",
        table(postgres.fetch_all(SCHEDULE_SQL.rstrip(";"))),
        "## PostgreSQL: is any technician slot booked twice?",
        "```sql\nSELECT technician_id, visit_date, slot, count(*) FROM schedule\nWHERE status IN ('held', 'confirmed')\n"
        "GROUP BY technician_id, visit_date, slot HAVING count(*) > 1;\n```", table(day.double_bookings()),
        "## MongoDB: cases sent to a human",
        "```js\ndb.human_cases.find(\n  { status: \"open\" },\n  { _id: 0, customer_name: 1, kind: 1, priority: 1, may_call: 1, reason: 1 }\n"
        ").sort({ priority: 1, created_at: 1 })\n```", f"```json\n{show(cases)}\n```",
        "## MongoDB: one saved document from `decision_logs`",
        f"```json\n{show(mongo.database().decision_logs.find_one({'code': 'DANGER'}))}\n```",
        "## PostgreSQL schema", f"```sql\n{SCHEMA.read_text(encoding='utf-8').strip()}\n```"]) + "\n"


if __name__ == "__main__":
    results = day.run_day()
    (DOCS / "FULL_DAY_RUN.md").write_text(day_report(results), encoding="utf-8")
    (DOCS / "DATABASE_PROOF.md").write_text(database_report(), encoding="utf-8")
    for r in results:
        print(f"{r['customer_name']:<16} {r['status']:<7} {r['decision']['reason']}")
    print(day.impact())
