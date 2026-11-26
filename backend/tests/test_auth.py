from sqlalchemy import select

from app.models import User
from tests.conftest import register


def test_register_login_me(client, db):
    headers = register(client)
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["name"] == "Asha Rao" and me["email"] == "asha@example.com"
    assert me["onboarding_complete"] is False

    # Password is stored hashed, never in plain text
    stored = db.scalar(select(User).where(User.email == "asha@example.com"))
    assert stored.password_hash != "secret123" and stored.password_hash.startswith("$2")

    login = client.post("/api/auth/login", json={"email": "ASHA@example.com", "password": "secret123"})
    assert login.status_code == 200
    assert login.json()["user"]["id"] == me["id"]


def test_wrong_password_and_duplicate_email(client):
    register(client)
    assert client.post("/api/auth/login", json={"email": "asha@example.com", "password": "wrong999"}).status_code == 401
    dup = client.post("/api/auth/register", json={"name": "A", "email": "asha@example.com", "password": "secret123"})
    assert dup.status_code == 422  # name too short
    dup = client.post("/api/auth/register", json={"name": "Asha", "email": "asha@example.com", "password": "secret123"})
    assert dup.status_code == 409


def test_validation(client):
    bad = client.post("/api/auth/register", json={"name": "Ravi", "email": "not-an-email", "password": "secret123"})
    assert bad.status_code == 422
    weak = client.post("/api/auth/register", json={"name": "Ravi", "email": "ravi@example.com", "password": "short"})
    assert weak.status_code == 422
    letters = client.post("/api/auth/register", json={"name": "Ravi", "email": "ravi@example.com", "password": "onlyletters"})
    assert letters.status_code == 422


def test_protected_routes_need_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/recommendations", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_account_update_password_change_and_delete(client):
    headers = register(client)
    updated = client.put("/api/account", json={"name": "Asha R", "email": "asha.r@example.com"}, headers=headers)
    assert updated.json()["email"] == "asha.r@example.com"

    assert client.put("/api/account/password", json={"current_password": "nope", "new_password": "newpass123"},
                      headers=headers).status_code == 400
    assert client.put("/api/account/password", json={"current_password": "secret123", "new_password": "newpass123"},
                      headers=headers).status_code == 204
    assert client.post("/api/auth/login", json={"email": "asha.r@example.com", "password": "newpass123"}).status_code == 200

    assert client.request("DELETE", "/api/account", json={"password": "newpass123"}, headers=headers).status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401
