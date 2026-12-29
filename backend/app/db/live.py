"""Creates the live workspace once. Unlike the simulation, it is never reset."""
import os
from pathlib import Path

from sqlalchemy import text

from app import accounts, config
from app.db import postgres
from app.db.seed import SCHEMA, TECHNICIANS

ACCOUNTS = Path(__file__).with_name("accounts.sql")


def setup() -> None:
    with config.use_workspace("live"):
        with postgres.get_engine().begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(4711)"))  # two servers starting together take turns
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS live"))
            if conn.execute(text("SELECT to_regclass('live.users')")).scalar() is None:
                conn.exec_driver_sql(SCHEMA.read_text(encoding="utf-8"))
                conn.exec_driver_sql(ACCOUNTS.read_text(encoding="utf-8"))
                conn.execute(text("INSERT INTO technicians VALUES (:id, :name)"),
                             [{"id": i, "name": n} for i, n in TECHNICIANS])
        email, password = os.getenv("TEAM_EMAIL"), os.getenv("TEAM_PASSWORD")
        if email and password:
            accounts.save_team_account(email, password)
