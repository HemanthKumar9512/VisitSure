import time

import pytest
from fastapi.testclient import TestClient

from app import api
from app.db import postgres


@pytest.fixture
def client(fake_model, monkeypatch):
    monkeypatch.setattr(api, "PAUSE_SECONDS", 0)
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
