# tests/integration/test_ownership.py
"""
Integration tests verifying that calculations belong to the signed-in user.

These tests drive the real FastAPI app (via TestClient) against the test
database, so they exercise registration, login, JWT auth, the calculation
routes, and the persisted rows together.
"""
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.calculation import Calculation

PASSWORD = "SecurePass123!"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def register_and_login(client: TestClient) -> dict:
    """Register a brand-new user and log in; return the login response body."""
    suffix = uuid4().hex[:10]
    user = {
        "first_name": "Owner",
        "last_name": "Test",
        "email": f"owner_{suffix}@example.com",
        "username": f"owner_{suffix}",
        "password": PASSWORD,
        "confirm_password": PASSWORD,
    }
    reg = client.post("/auth/register", json=user)
    assert reg.status_code == 201, reg.text

    login = client.post("/auth/login", json={"username": user["username"], "password": PASSWORD})
    assert login.status_code == 200, login.text
    return login.json()


def auth_headers(login_data: dict) -> dict:
    return {"Authorization": f"Bearer {login_data['access_token']}"}


@pytest.fixture
def alice(client):
    return register_and_login(client)


@pytest.fixture
def bob(client):
    return register_and_login(client)


def create_calc(client, owner, payload=None):
    payload = payload or {"type": "addition", "inputs": [2, 3]}
    resp = client.post("/calculations", json=payload, headers=auth_headers(owner))
    assert resp.status_code == 201, resp.text
    return resp.json()


# ------------------------------------------------------------------------------
# Saved record belongs to the signed-in user
# ------------------------------------------------------------------------------
def test_created_calculation_is_owned_by_signed_in_user(client, alice, db_session):
    calc = create_calc(client, alice)

    # API response reports the signed-in user as owner
    assert calc["user_id"] == alice["user_id"]

    # The persisted row agrees
    row = db_session.query(Calculation).filter(Calculation.id == UUID(calc["id"])).first()
    assert row is not None
    assert row.user_id == UUID(alice["user_id"])
    assert row.result == 5


def test_client_supplied_user_id_is_ignored(client, alice, bob, db_session):
    """Even if the client claims another real user's id, the token's user owns the record."""
    calc = create_calc(
        client,
        alice,
        {"type": "multiplication", "inputs": [3, 4], "user_id": bob["user_id"]},
    )

    assert calc["user_id"] == alice["user_id"]
    assert calc["user_id"] != bob["user_id"]

    row = db_session.query(Calculation).filter(Calculation.id == UUID(calc["id"])).first()
    assert row.user_id == UUID(alice["user_id"])


def test_unauthenticated_create_is_rejected(client, db_session):
    before = db_session.query(Calculation).count()
    resp = client.post("/calculations", json={"type": "addition", "inputs": [1, 1]})
    assert resp.status_code == 401
    assert db_session.query(Calculation).count() == before


# ------------------------------------------------------------------------------
# Other users cannot see or touch the record
# ------------------------------------------------------------------------------
def test_list_only_returns_own_calculations(client, alice, bob):
    alice_calc = create_calc(client, alice)
    bob_calc = create_calc(client, bob)

    alice_list = client.get("/calculations", headers=auth_headers(alice)).json()
    bob_list = client.get("/calculations", headers=auth_headers(bob)).json()

    assert {c["id"] for c in alice_list} == {alice_calc["id"]}
    assert {c["id"] for c in bob_list} == {bob_calc["id"]}
    assert all(c["user_id"] == alice["user_id"] for c in alice_list)
    assert all(c["user_id"] == bob["user_id"] for c in bob_list)


def test_other_user_cannot_read_calculation(client, alice, bob):
    calc = create_calc(client, alice)
    resp = client.get(f"/calculations/{calc['id']}", headers=auth_headers(bob))
    assert resp.status_code == 404

    # Owner still can
    resp = client.get(f"/calculations/{calc['id']}", headers=auth_headers(alice))
    assert resp.status_code == 200
    assert resp.json()["user_id"] == alice["user_id"]


def test_other_user_cannot_update_calculation(client, alice, bob, db_session):
    calc = create_calc(client, alice)
    resp = client.put(
        f"/calculations/{calc['id']}",
        json={"inputs": [100, 200]},
        headers=auth_headers(bob),
    )
    assert resp.status_code == 404

    row = db_session.query(Calculation).filter(Calculation.id == UUID(calc["id"])).first()
    assert row.inputs == [2, 3]
    assert row.result == 5
    assert row.user_id == UUID(alice["user_id"])


def test_other_user_cannot_delete_calculation(client, alice, bob, db_session):
    calc = create_calc(client, alice)
    resp = client.delete(f"/calculations/{calc['id']}", headers=auth_headers(bob))
    assert resp.status_code == 404

    row = db_session.query(Calculation).filter(Calculation.id == UUID(calc["id"])).first()
    assert row is not None
    assert row.user_id == UUID(alice["user_id"])
