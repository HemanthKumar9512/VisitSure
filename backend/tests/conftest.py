"""Tests use their own databases and never trace or call a real model."""
import os

import psycopg
import pytest

os.environ["LANGSMITH_TRACING"] = "false"

from app import config  # noqa: E402

MAIN_URL = config.DATABASE_URL
_base, _, _query = MAIN_URL.partition("?")
config.DATABASE_URL = _base.rsplit("/", 1)[0] + "/visitsure_test" + (f"?{_query}" if _query else "")
config.MONGODB_DB = "visitsure_test"


def _create_test_database() -> None:
    with psycopg.connect(MAIN_URL, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = 'visitsure_test'").fetchone()
        if not exists:
            conn.execute("CREATE DATABASE visitsure_test")


_create_test_database()


@pytest.fixture(autouse=True)
def fresh_data() -> None:
    from app.db.seed import reset
    reset()
