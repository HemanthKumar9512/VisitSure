"""Tests use their own databases, one per parallel worker, and never trace or call a real model."""
import os
import time

import psycopg
import pytest

os.environ["LANGSMITH_TRACING"] = "false"

from app import config  # noqa: E402

TEST_DB = "visitsure_test_" + os.getenv("PYTEST_XDIST_WORKER", "main")
MAIN_URL = config.DATABASE_URL
_base, _, _query = MAIN_URL.partition("?")
config.DATABASE_URL = _base.rsplit("/", 1)[0] + f"/{TEST_DB}" + (f"?{_query}" if _query else "")
config.MONGODB_DB = TEST_DB


def _create_test_database() -> None:
    with psycopg.connect(MAIN_URL, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)).fetchone()
        if not exists:
            try:
                conn.execute(f"CREATE DATABASE {TEST_DB}")
            except psycopg.errors.ObjectInUse:  # another worker is copying the template
                time.sleep(1)
                conn.execute(f"CREATE DATABASE {TEST_DB}")

        # Faster commits for throwaway data. Locks and unique indexes behave exactly the same.
        conn.execute(f"ALTER DATABASE {TEST_DB} SET synchronous_commit = off")


_create_test_database()


@pytest.fixture
def fresh_data() -> None:
    from app.db.seed import reset
    reset()


@pytest.fixture
def fake_model(monkeypatch, fresh_data):
    """Starts from fresh data. Returns a function that installs a FakeModel, so no test can reach a real one."""
    from app import llm
    from tests.fake_model import FakeModel

    def install(**options) -> FakeModel:
        model = FakeModel(**options)
        monkeypatch.setattr(llm, "get_model", lambda: model)
        return model
    install()
    return install
