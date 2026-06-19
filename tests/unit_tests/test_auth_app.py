from uuid import uuid4

from fastapi.testclient import TestClient

from api.app import app

client = TestClient(app)


def _unique_email() -> str:
    return f"user-{uuid4().hex}@example.com"


def test_register_login_and_me_flow() -> None:
    email = _unique_email()
    password = "CorrectHorse123"

    register_response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": "Demo User",
        },
    )

    assert register_response.status_code == 201
    register_payload = register_response.json()
    assert register_payload["access_token"]
    assert register_payload["token_type"] == "bearer"
    assert register_payload["user"]["email"] == email
    assert "password_hash" not in register_payload["user"]

    login_response = client.post(
        "/api/auth/login",
        json={"email": email.upper(), "password": password},
    )

    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    me_response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert me_response.status_code == 200
    assert me_response.json()["email"] == email


def test_register_rejects_duplicate_email() -> None:
    email = _unique_email()
    payload = {"email": email, "password": "CorrectHorse123"}

    first_response = client.post("/api/auth/register", json=payload)
    second_response = client.post("/api/auth/register", json=payload)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_login_rejects_invalid_password() -> None:
    email = _unique_email()
    client.post(
        "/api/auth/register",
        json={"email": email, "password": "CorrectHorse123"},
    )

    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "WrongPassword123"},
    )

    assert response.status_code == 401


def test_me_requires_bearer_token() -> None:
    response = client.get("/api/auth/me")

    assert response.status_code == 401
