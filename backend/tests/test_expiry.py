from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import update

from app.database import utcnow
from app.models import ActivationCode

MACHINE = {
    "machine_id": "PC-EXPIRY-001",
    "machine_name": "有效期测试机",
    "os_info": "Windows 11 Pro",
}


def _create_code(
    client: TestClient,
    headers: dict[str, str],
    **expiry: object,
) -> dict:
    response = client.post(
        "/api/v1/admin/activation-codes",
        json={"count": 1, "note": "有效期测试", **expiry},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["items"][0]


def _activate(client: TestClient, code: str) -> dict:
    response = client.post(
        "/api/v1/client/activate",
        json={"activation_code": code, **MACHINE, "client_nonce": "expiry-test-nonce-0001"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _force_expire(client: TestClient, code_id: int) -> None:
    async def apply() -> None:
        async with client.app.state.db.session_factory() as session:
            await session.execute(
                update(ActivationCode)
                .where(ActivationCode.id == code_id)
                .values(expires_at=utcnow() - timedelta(seconds=5))
            )
            await session.commit()

    asyncio.run(apply())


def test_create_codes_with_days_and_permanent_expiry(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    permanent = _create_code(client, auth_headers, expiry_mode="permanent")
    assert permanent["expires_at"] is None
    assert permanent["is_expired"] is False

    expiring = _create_code(client, auth_headers, expiry_mode="days", valid_days=7)
    expires_at = datetime.fromisoformat(expiring["expires_at"])
    expected = utcnow() + timedelta(days=7)
    assert abs((expires_at - expected).total_seconds()) < 90
    assert expiring["is_expired"] is False


def test_create_codes_with_specific_date(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    target = (utcnow() + timedelta(days=30)).replace(microsecond=0)
    created = _create_code(
        client,
        auth_headers,
        expiry_mode="date",
        expires_at=target.isoformat(),
    )

    expires_at = datetime.fromisoformat(created["expires_at"])
    assert expires_at == target
    assert created["is_expired"] is False


def test_expiry_request_validation(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    missing_days = client.post(
        "/api/v1/admin/activation-codes",
        json={"count": 1, "expiry_mode": "days"},
        headers=auth_headers,
    )
    assert missing_days.status_code == 422

    missing_date = client.post(
        "/api/v1/admin/activation-codes",
        json={"count": 1, "expiry_mode": "date"},
        headers=auth_headers,
    )
    assert missing_date.status_code == 422

    past = client.post(
        "/api/v1/admin/activation-codes",
        json={
            "count": 1,
            "expiry_mode": "date",
            "expires_at": (utcnow() - timedelta(days=1)).isoformat(),
        },
        headers=auth_headers,
    )
    assert past.status_code == 409
    assert "晚于当前时间" in past.json()["detail"]


def test_expired_code_blocks_status_activation_and_login(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    created = _create_code(client, auth_headers, expiry_mode="days", valid_days=1)
    code = created["code"]
    token = _activate(client, code)["license_token"]

    _force_expire(client, created["id"])

    listing = client.get("/api/v1/admin/activation-codes", headers=auth_headers)
    item = next(entry for entry in listing.json() if entry["id"] == created["id"])
    assert item["is_expired"] is True

    status = client.post(
        "/api/v1/client/status",
        json={"activation_code": code, "machine_id": MACHINE["machine_id"]},
    )
    assert status.status_code == 200
    assert status.json()["status"] == "expired"
    assert status.json()["is_active"] is False

    reactivation = client.post(
        "/api/v1/client/activate",
        json={"activation_code": code, **MACHINE},
    )
    assert reactivation.status_code == 403
    assert "过期" in reactivation.json()["detail"]

    login = client.post(
        "/api/v1/client/login",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert login.status_code == 403
    assert "过期" in login.json()["detail"]
