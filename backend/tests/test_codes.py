from __future__ import annotations

from fastapi.testclient import TestClient


def test_create_batch_codes_and_filter_list(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    response = client.post(
        "/api/v1/admin/activation-codes",
        json={"count": 3, "note": "首批测试"},
        headers=auth_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["count"] == 3
    assert len({item["code"] for item in body["items"]}) == 3
    assert all(item["status"] == "available" for item in body["items"])
    assert all(item["note"] == "首批测试" for item in body["items"])

    listing = client.get("/api/v1/admin/activation-codes", headers=auth_headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 3

    filtered = client.get(
        "/api/v1/admin/activation-codes?status=bound",
        headers=auth_headers,
    )
    assert filtered.status_code == 200
    assert filtered.json() == []

    searched = client.get(
        "/api/v1/admin/activation-codes?q=首批",
        headers=auth_headers,
    )
    assert searched.status_code == 200
    assert len(searched.json()) == 3


def test_create_custom_code_and_reject_duplicate(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    payload = {"custom_code": "my-code-2026", "count": 1}
    response = client.post(
        "/api/v1/admin/activation-codes",
        json=payload,
        headers=auth_headers,
    )

    assert response.status_code == 201
    assert response.json()["items"][0]["code"] == "MY-CODE-2026"

    duplicate = client.post(
        "/api/v1/admin/activation-codes",
        json=payload,
        headers=auth_headers,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "该激活码已存在"


def test_custom_code_validation(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    invalid_count = client.post(
        "/api/v1/admin/activation-codes",
        json={"custom_code": "CUSTOM-001", "count": 2},
        headers=auth_headers,
    )
    assert invalid_count.status_code == 422

    invalid_characters = client.post(
        "/api/v1/admin/activation-codes",
        json={"custom_code": "BAD CODE!", "count": 1},
        headers=auth_headers,
    )
    assert invalid_characters.status_code == 422


def test_creation_requires_admin(client: TestClient) -> None:
    response = client.post(
        "/api/v1/admin/activation-codes",
        json={"count": 1},
    )

    assert response.status_code == 401
