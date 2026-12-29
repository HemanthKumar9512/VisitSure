import time

import pytest
from fastapi.testclient import TestClient

from app import accounts, api
from app.db import postgres

REAL_WAIT = api.wait_until_heard


@pytest.fixture
def client(fake_model, monkeypatch):
    monkeypatch.setattr(api, "wait_until_heard", lambda: None)
    monkeypatch.setitem(api.app.dependency_overrides, accounts.team_member, lambda: {"role": "team"})
    with TestClient(api.app) as test_client:
        yield test_client


def test_manual_call_and_why_panel(client) -> None:
    call = client.post("/api/calls", json={"customer_id": 1, "visit_id": 1}).json()
    client.post(f"/api/calls/{call['call_id']}/turns", json={"type": "key", "value": "1"})
    assert client.get(f"/api/calls/{call['call_id']}").json()["waiting_for"] == "wait_for_customer"
    assert client.get("/api/visits/1/why").json()[0]["code"] == "KEY_CONFIRM"
    assert client.get("/api/state").json()["impact"]["confirmed_visits"] == 1


def test_double_book_button_accepts_one_and_changes_nothing(client) -> None:
    before = client.get("/api/state").json()["bookings"]
    result = client.post("/api/double-book").json()
    assert sorted(r["accepted"] for r in result["results"]) == [False, True]
    assert result["rows_in_database"] == 1
    assert client.get("/api/state").json()["bookings"] == before
    assert postgres.fetch_one("SELECT count(*) AS n FROM visits")["n"] == 10


def test_human_keeps_a_danger_visit(client) -> None:
    client.post("/api/run/case/6")
    deadline = time.time() + 30
    while api.busy.locked() and time.time() < deadline:
        time.sleep(0.1)
    state = client.get("/api/state").json()
    assert state["impact"]["confirmed_visits"] == 0  # a dangerous visit does not count as confirmed
    client.post(f"/api/cases/{state['cases'][0]['id']}/resolve", json={"action": "keep"})
    after = client.get("/api/state").json()
    assert after["cases"] == [] and after["impact"]["confirmed_visits"] == 1


def test_bad_requests(client) -> None:
    call = client.post("/api/calls", json={"customer_id": 1, "visit_id": 1}).json()
    assert client.post(f"/api/calls/{call['call_id']}/turns", json={"type": "speech", "value": " "}).status_code == 400
    client.post(f"/api/calls/{call['call_id']}/turns", json={"type": "key", "value": "2"})
    assert client.post(f"/api/calls/{call['call_id']}/turns", json={"type": "key", "value": "1"}).status_code == 409
    assert client.post("/api/run/case/99").status_code == 404


def test_yesterdays_demo_is_replaced_on_a_new_day(client) -> None:
    postgres.execute("UPDATE schedule SET visit_date = visit_date - 1")
    state = client.get("/api/state").json()
    assert len(state["bookings"]) == 10
    assert client.get("/api/state").json()["bookings"] == state["bookings"]


def wait_for(condition, seconds: float = 20) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return False


def test_a_simulated_call_waits_until_its_line_was_heard(client, monkeypatch) -> None:
    monkeypatch.setattr(api, "wait_until_heard", REAL_WAIT)
    client.post("/api/run/case/1")
    recent = lambda: client.get("/api/state").json()["calls"]
    lines = lambda: len(client.get(f"/api/calls/{recent()[0]['call_id']}").json()["turns"])
    assert wait_for(lambda: recent() and lines() == 1)
    time.sleep(1)
    assert lines() == 1  # still only the greeting, because nobody has heard it yet
    client.post(f"/api/calls/{recent()[0]['call_id']}/heard", json={"lines": 1})
    assert wait_for(lambda: lines() == 3)  # the key press and the next reply
    client.post("/api/run/stop")
    assert wait_for(lambda: not api.busy.locked(), 5)


def test_calls_work_after_the_database_drops_its_connections(client) -> None:
    """A free database can restart at any time. The next call must open new connections by itself."""
    visit = client.get("/api/state").json()["to_call"][0]
    ids = {"customer_id": visit["customer_id"], "visit_id": visit["visit_id"]}
    call = client.post("/api/calls", json=ids).json()
    postgres.fetch_all("""SELECT pg_terminate_backend(pid) FROM pg_stat_activity
                          WHERE datname = current_database() AND pid <> pg_backend_pid()""")
    reply = client.post(f"/api/calls/{call['call_id']}/turns", json={"type": "key", "value": "1"})
    assert reply.status_code == 200
