"""Restore the starting state. Run from backend/:  python -m app.db.seed"""
from datetime import timedelta
from pathlib import Path

from sqlalchemy import text

from app import config
from app.db import mongo, postgres

SCHEMA = Path(__file__).with_name("schema.sql")
TABLES = "schedule, call_responses, waiting_list, visits, technicians, customers"

TECHNICIANS = [(1, "Ramesh Yadav"), (2, "Imran Sheikh"), (3, "Lakshmi Nair")]

# (customer id, name, language, appliance, problem, slot, technician id)
VISITS = [
    (1, "Asha Verma", "hi", "Washing machine", "Does not spin", "09-11", 1),
    (2, "Rahul Mehta", "en", "Refrigerator", "Not cooling", "09-11", 2),
    (3, "Sunita Devi", "hi", "Water purifier", "Leaking", "09-11", 3),
    (4, "Karthik Iyer", "en", "Air conditioner", "Weak cooling", "11-13", 1),
    (5, "Farah Khan", "en", "Microwave", "Not heating", "11-13", 2),
    (6, "Manoj Tiwari", "hi", "Geyser", "Water stays cold", "11-13", 3),
    (7, "Priya Reddy", "en", "Dishwasher", "Does not drain", "14-16", 1),
    (8, "Harpreet Singh", "hi", "Television", "No picture", "14-16", 2),
    (9, "Neha Joshi", "hi", "Mixer grinder", "Motor is jammed", "16-18", 1),
    (10, "Joseph D'Souza", "en", "Chimney", "Low suction", "16-18", 3),
]

# (customer id, name, language, appliance, problem, priority, days waiting, preferred slots)
WAITING = [
    (11, "Vikram Rathore", "hi", "Refrigerator", "Stopped working", 1, 1, ["09-11", "11-13"]),
    (12, "Meena Pillai", "en", "Washing machine", "Will not start", 2, 4, ["14-16", "16-18"]),
    (13, "Arjun Das", "en", "Air conditioner", "Water dripping", 2, 2, ["11-13", "14-16"]),
    (14, "Kavita Sharma", "hi", "Geyser", "Trips the switch", 3, 5, ["09-11", "16-18"]),
]


def reset() -> None:
    day = config.tomorrow()
    with postgres.get_engine().begin() as conn:
        # Old simulated calls are removed from the LangGraph checkpoints too, so they cannot resume.
        for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
            if conn.execute(text("SELECT to_regclass(:t)"), {"t": f"public.{table}"}).scalar():
                conn.execute(text(f"DELETE FROM public.{table} WHERE thread_id NOT LIKE 'live-%'"))
        conn.execute(text(f"DROP TABLE IF EXISTS {TABLES} CASCADE"))
        conn.exec_driver_sql(SCHEMA.read_text(encoding="utf-8"))
        conn.execute(text("INSERT INTO technicians VALUES (:id, :name)"),
                     [{"id": i, "name": n} for i, n in TECHNICIANS])
        # +91 00000 numbers cannot exist in India, so nobody real can be called.
        conn.execute(text("INSERT INTO customers (id, name, phone, language) VALUES (:id, :name, :phone, :lang)"),
                     [{"id": r[0], "name": r[1], "phone": f"+91 00000 {r[0]:05d}", "lang": r[2]}
                      for r in VISITS + WAITING])
        conn.execute(text("INSERT INTO visits (id, customer_id, visit_date, appliance, problem) "
                          "VALUES (:id, :id, :day, :appliance, :problem)"),
                     [{"id": r[0], "day": day, "appliance": r[3], "problem": r[4]} for r in VISITS])
        conn.execute(text("SELECT setval(pg_get_serial_sequence('visits', 'id'), 100)"))
        conn.execute(text("INSERT INTO schedule (technician_id, visit_id, visit_date, slot, status) "
                          "VALUES (:tech, :visit, :day, :slot, 'held')"),
                     [{"tech": r[6], "visit": r[0], "day": day, "slot": r[5]} for r in VISITS])
        conn.execute(text("INSERT INTO waiting_list (id, customer_id, appliance, problem, priority, joined_at, "
                          "preferred_slots) VALUES (:id, :cust, :appliance, :problem, :priority, :joined, :slots)"),
                     [{"id": n, "cust": r[0], "appliance": r[3], "problem": r[4], "priority": r[5],
                       "joined": config.now() - timedelta(days=r[6]), "slots": r[7]}
                      for n, r in enumerate(WAITING, start=1)])
    mongo.clear()


if __name__ == "__main__":
    reset()
    print(f"Reset done. Schedule for {config.tomorrow()}:")
    for row in postgres.schedule_by_technician(config.tomorrow()):
        print(f"  {row['technician']:<14} {row['slot']}  {row['customer']:<16} {row['status']}")
    print("Free:", [(r["slot"], r["technician"]) for r in postgres.free_slots(config.tomorrow())])
