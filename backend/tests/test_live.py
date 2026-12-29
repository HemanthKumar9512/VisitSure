"""Accounts, real bookings and who may do what."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import accounts, api, config
from app.db import live, postgres
from app.db.seed import reset

TEAM = {"email": "team@visitsure.test", "password": "only-for-tests"}


@pytest.fixture
def new_client(fake_model, monkeypatch):
    """Returns a function that opens a separate browser. Live data starts empty."""
    monkeypatch.setenv("TEAM_EMAIL", TEAM["email"])
    monkeypatch.setenv("TEAM_PASSWORD", TEAM["password"])
    live.setup()
    with config.use_workspace("live"):
        postgres.execute("TRUNCATE sessions, users, schedule, call_responses, waiting_list, visits, customers "
                         "RESTART IDENTITY CASCADE")
    accounts.failures.clear()
    with TestClient(api.app):  # starts the server once, which also creates the team account
        yield lambda: TestClient(api.app)


def person(new_client, number: int) -> TestClient:
    client = new_client()
    reply = client.post("/api/auth/signup", json={
        "name": f"Test Person {number}", "email": f"person{number}@example.com", "password": "only-for-tests",
        "phone": f"000000000{number}", "language": "en"})
    assert reply.status_code == 201
    return client


@pytest.fixture
def team(new_client) -> TestClient:
    client = new_client()
    assert client.post("/api/auth/login", json=TEAM).json()["role"] == "team"
    return client


def form(slot: str = "09-11", days: int = 0, **changes) -> dict:
    return {"date": str(config.tomorrow() + timedelta(days=days)), "slot": slot, "appliance": "Geyser",
            "problem": "Water stays cold", "landmark": "Near the bus stand", **changes}


def test_nothing_is_open_without_signing_in(new_client) -> None:
    client = new_client()
    assert client.get("/api/auth/me").json() is None
    for path in ("/api/state", "/api/events", "/api/my/bookings", "/api/team/bookings", "/api/availability"):
        assert client.get(path).status_code == 401, path
    for path in ("/api/reset", "/api/run/day", "/api/double-book"):
        assert client.post(path).status_code == 401, path


def test_a_customer_cannot_use_team_pages(new_client) -> None:
    client = person(new_client, 1)
    assert client.get("/api/state").status_code == 403
    assert client.get("/api/team/bookings").status_code == 403
    assert client.post("/api/reset").status_code == 403
    client.post("/api/my/bookings", json=form())
    visit = client.get("/api/my/bookings").json()[0]
    assert client.post(f"/api/team/bookings/{visit['id']}/approve", json={}).status_code == 403


def test_sign_up_cannot_create_a_team_member(new_client) -> None:
    client = new_client()
    client.post("/api/auth/signup", json={"name": "Test", "email": "x@example.com", "password": "only-for-tests",
                                          "phone": "0000000009", "role": "team"})
    assert client.get("/api/auth/me").json()["role"] == "customer"


def test_passwords_are_hashed_and_wrong_ones_are_limited(new_client) -> None:
    person(new_client, 1)
    with config.use_workspace("live"):
        assert "only-for-tests" not in str(postgres.fetch_all("SELECT * FROM users"))
    client = new_client()
    wrong = {"email": "person1@example.com", "password": "wrong-password"}
    codes = [client.post("/api/auth/login", json=wrong).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


def test_signing_out_ends_the_session(new_client) -> None:
    client = person(new_client, 1)
    token = client.cookies[accounts.COOKIE]
    client.post("/api/auth/logout")
    thief = new_client()
    thief.cookies.set(accounts.COOKIE, token)
    assert thief.get("/api/auth/me").json() is None
    assert thief.get("/api/my/bookings").status_code == 401


def test_book_approve_then_call_to_confirm(new_client, team) -> None:
    client = person(new_client, 1)
    assert client.post("/api/my/bookings", json=form()).status_code == 201
    visit = team.get("/api/team/bookings").json()["bookings"][0]
    assert visit["status"] == "requested" and visit["technician"] == "Ramesh Yadav"
    assert team.get("/api/state?workspace=live").json()["to_call"] == []  # not approved, so not called

    assert team.post(f"/api/team/bookings/{visit['id']}/approve", json={"note": "See you soon"}).status_code == 200
    to_call = team.get("/api/state?workspace=live").json()["to_call"]
    call = team.post("/api/calls?workspace=live", json={k: to_call[0][k] for k in ("customer_id", "visit_id")}).json()
    team.post(f"/api/calls/{call['call_id']}/turns?workspace=live", json={"type": "key", "value": "1"})
    detail = team.get(f"/api/calls/{call['call_id']}?workspace=live").json()
    assert detail["waiting_for"] is None  # the problem and landmark are known, so nothing more is asked
    mine = client.get("/api/my/bookings").json()[0]
    assert (mine["status"], mine["review_note"]) == ("confirmed", "See you soon")


def test_customers_see_and_change_only_their_own_visits(new_client) -> None:
    first, second = person(new_client, 1), person(new_client, 2)
    first.post("/api/my/bookings", json=form())
    visit = first.get("/api/my/bookings").json()[0]["id"]
    assert second.get("/api/my/bookings").json() == []
    assert second.post(f"/api/my/bookings/{visit}/cancel").status_code == 409
    assert second.post(f"/api/my/bookings/{visit}/move", json={"date": form()["date"], "slot": "14-16"}).status_code == 409
    assert first.get("/api/my/bookings").json()[0]["status"] == "requested"


def test_four_people_want_three_places(new_client) -> None:
    clients = [person(new_client, n) for n in range(1, 5)]
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda c: c.post("/api/my/bookings", json=form()).status_code, clients))
    assert sorted(codes) == [201, 201, 201, 409]
    assert clients[0].get("/api/availability").json()["days"][0]["free"]["09-11"] == 0
    with config.use_workspace("live"):  # the refused visit left nothing behind
        assert postgres.fetch_one("SELECT count(*) AS n FROM visits")["n"] == 3


def test_cancel_and_reject_free_the_slot(new_client, team) -> None:
    client = person(new_client, 1)
    free = lambda: client.get("/api/availability").json()["days"][0]["free"]["09-11"]
    client.post("/api/my/bookings", json=form())
    client.post("/api/my/bookings", json=form())
    first, second = client.get("/api/my/bookings").json()
    assert free() == 1
    client.post(f"/api/my/bookings/{first['id']}/cancel")
    team.post(f"/api/team/bookings/{second['id']}/reject", json={"note": "We do not serve this area"})
    assert free() == 3
    assert team.post(f"/api/team/bookings/{first['id']}/approve", json={}).status_code == 409
    assert client.get("/api/my/bookings").json()[1]["review_note"] == "We do not serve this area"


def test_moving_to_a_full_slot_keeps_the_old_one(new_client, team) -> None:
    for n in range(1, 4):
        person(new_client, n).post("/api/my/bookings", json=form("14-16", days=2))
    client = person(new_client, 4)
    client.post("/api/my/bookings", json=form())
    visit = client.get("/api/my/bookings").json()[0]
    target = {"date": form(days=2)["date"], "slot": "14-16"}
    assert client.post(f"/api/my/bookings/{visit['id']}/move", json=target).status_code == 409
    assert client.get("/api/my/bookings").json()[0]["slot"] == "09-11"
    assert client.post(f"/api/my/bookings/{visit['id']}/move", json={**target, "slot": "16-18"}).status_code == 200
    moved = client.get("/api/my/bookings").json()[0]
    assert (moved["date"], moved["slot"], moved["status"]) == (target["date"], "16-18", "requested")


def test_the_team_can_add_a_booking_and_danger_is_marked(new_client, team) -> None:
    extra = {"name": "Phone Caller", "phone": "00000 00077", "problem": "There is a burning smell"}
    assert team.post("/api/team/bookings", json=form(**extra)).status_code == 201
    visit = team.get("/api/team/bookings").json()["bookings"][0]
    assert visit["status"] == "booked" and visit["danger"]


@pytest.mark.parametrize("changes", [{"date": "2020-01-01"}, {"slot": "10-12"}, {"appliance": "Car"}, {"problem": " "}])
def test_bad_bookings_are_refused(new_client, changes) -> None:
    assert person(new_client, 1).post("/api/my/bookings", json=form(**changes)).status_code == 422


def test_resetting_the_simulation_keeps_real_bookings(new_client) -> None:
    client = person(new_client, 1)
    client.post("/api/my/bookings", json=form())
    reset()
    assert len(client.get("/api/my/bookings").json()) == 1
