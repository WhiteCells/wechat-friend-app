from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_check(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "activation-service"


def test_admin_can_login_and_read_profile(client: TestClient) -> None:
    unauthorized = client.get("/api/v1/admin/auth/me")
    assert unauthorized.status_code == 401

    failed = client.post(
        "/api/v1/admin/auth/login",
        json={"username": "admin", "password": "wrong-password"},
    )
    assert failed.status_code == 401
    assert failed.json()["detail"] == "用户名或密码错误"

    response = client.post(
        "/api/v1/admin/auth/login",
        json={"username": "admin", "password": "TestPass123!"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["admin"]["username"] == "admin"
    assert body["admin"]["last_login_at"] is not None

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    profile = client.get("/api/v1/admin/auth/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["id"] == body["admin"]["id"]


def test_protected_admin_endpoints_require_token(client: TestClient) -> None:
    response = client.get("/api/v1/admin/dashboard")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_admin_endpoints_reject_invalid_token(client: TestClient) -> None:
    response = client.get(
        "/api/v1/admin/dashboard",
        headers={"Authorization": "Bearer not-a-real-token"},
    )

    assert response.status_code == 401
    assert "无效" in response.json()["detail"]
