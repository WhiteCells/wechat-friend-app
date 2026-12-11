from __future__ import annotations

import os
import re
from collections.abc import Iterator

import pymysql
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.main import create_app

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "mysql+aiomysql://activation_app:activation_app_password"
    "@127.0.0.1:3306/activation_service_test?charset=utf8mb4",
)


def _database_identifier(url: str) -> str:
    database = make_url(url).database
    if not database or not re.fullmatch(r"[A-Za-z0-9_]+", database):
        raise RuntimeError("TEST_DATABASE_URL must point to a simple MySQL database name")
    return database


def _server_connection(url: str) -> pymysql.Connection:
    parsed = make_url(url)
    return pymysql.connect(
        host=parsed.host or "127.0.0.1",
        port=parsed.port or 3306,
        user=parsed.username,
        password=parsed.password,
        charset="utf8mb4",
        autocommit=True,
        connect_timeout=10,
    )


def _create_test_database(url: str) -> None:
    database = _database_identifier(url)
    with _server_connection(url) as connection, connection.cursor() as cursor:
        cursor.execute(f"DROP DATABASE IF EXISTS `{database}`")
        cursor.execute(
            f"CREATE DATABASE `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
        )


def _drop_test_database(url: str) -> None:
    database = _database_identifier(url)
    with _server_connection(url) as connection, connection.cursor() as cursor:
        cursor.execute(f"DROP DATABASE IF EXISTS `{database}`")


@pytest.fixture()
def client() -> Iterator[TestClient]:
    _create_test_database(TEST_DATABASE_URL)
    settings = Settings(
        environment="test",
        database_url=TEST_DATABASE_URL,
        admin_username="admin",
        admin_password="TestPass123!",
        jwt_secret="test-admin-secret-with-enough-entropy",
        license_token_secret="test-license-secret-with-enough-entropy",
        admin_token_expire_minutes=60,
        license_token_expire_minutes=5,
        online_threshold_seconds=300,
        cors_origins=["http://localhost:5173"],
    )
    app = create_app(settings)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        _drop_test_database(TEST_DATABASE_URL)


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/admin/auth/login",
        json={"username": "admin", "password": "TestPass123!"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def create_code(client: TestClient, auth_headers: dict[str, str]):
    def factory(count: int = 1, note: str | None = None) -> list[dict]:
        response = client.post(
            "/api/v1/admin/activation-codes",
            json={"count": count, "note": note},
            headers=auth_headers,
        )
        assert response.status_code == 201, response.text
        return response.json()["items"]

    return factory
