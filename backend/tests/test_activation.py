from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

MACHINE_A = {
    "machine_id": "PC-A-001",
    "machine_name": "设计工作站 A",
    "os_info": "Windows 11 Pro",
}
MACHINE_B = {
    "machine_id": "PC-B-002",
    "machine_name": "渲染节点 B",
    "os_info": "Ubuntu 24.04",
}


def _activate(client: TestClient, code: str, machine: dict[str, str]) -> Any:
    return client.post(
        "/api/v1/client/activate",
        json={"activation_code": code, **machine},
    )


def _create_code(client: TestClient, headers: dict[str, str], note: str = "测试") -> str:
    response = client.post(
        "/api/v1/admin/activation-codes",
        json={"count": 1, "note": note},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["items"][0]["code"]


def test_full_activation_binding_login_and_unbind_flow(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    first_code = _create_code(client, auth_headers, "主授权")
    second_code = _create_code(client, auth_headers, "备用授权")

    activated = _activate(client, first_code, MACHINE_A)
    assert activated.status_code == 200, activated.text
    activation_body = activated.json()
    assert activation_body["status"] == "active"
    assert activation_body["login_allowed"] is True
    assert activation_body["machine_id"] == MACHINE_A["machine_id"]
    assert activation_body["license_token"]

    # A repeated activation from the same machine refreshes its license token.
    repeated = _activate(client, first_code, MACHINE_A)
    assert repeated.status_code == 200
    assert repeated.json()["license_token"]

    status = client.post(
        "/api/v1/client/status",
        json={"activation_code": first_code, "machine_id": MACHINE_A["machine_id"]},
    )
    assert status.status_code == 200
    assert status.json()["status"] == "active"
    assert status.json()["is_active"] is True

    # One code cannot be shared by two machines.
    other_machine = _activate(client, first_code, MACHINE_B)
    assert other_machine.status_code == 409
    assert "其他设备" in other_machine.json()["detail"]

    # One machine cannot claim a second code.
    second_code_for_a = _activate(client, second_code, MACHINE_A)
    assert second_code_for_a.status_code == 409
    assert "只能绑定一个激活码" in second_code_for_a.json()["detail"]

    login = client.post(
        "/api/v1/client/login",
        headers={"Authorization": f"Bearer {activation_body['license_token']}"},
    )
    assert login.status_code == 200, login.text
    assert login.json()["login_allowed"] is True
    assert login.json()["activation_code"] == first_code

    no_token = client.post("/api/v1/client/login")
    assert no_token.status_code == 401

    bad_token = client.post(
        "/api/v1/client/login",
        headers={"Authorization": "Bearer forged-token"},
    )
    assert bad_token.status_code == 401

    dashboard = client.get("/api/v1/admin/dashboard", headers=auth_headers)
    assert dashboard.status_code == 200
    stats = dashboard.json()["stats"]
    assert stats["total_codes"] == 2
    assert stats["bound_codes"] == 1
    assert stats["available_codes"] == 1
    assert stats["total_devices"] == 1
    assert stats["online_devices"] == 1
    assert stats["occupancy_rate"] == 50.0

    devices = client.get("/api/v1/admin/devices", headers=auth_headers)
    assert devices.status_code == 200
    assert len(devices.json()) == 1
    assert devices.json()[0]["bound_code"]["code"] == first_code
    assert devices.json()[0]["is_online"] is True

    codes = client.get("/api/v1/admin/activation-codes", headers=auth_headers).json()
    bound_code = next(item for item in codes if item["code"] == first_code)
    assert bound_code["status"] == "bound"
    assert bound_code["bound_device"]["machine_id"] == MACHINE_A["machine_id"]

    # Manual unbind frees both sides and invalidates the old access token.
    unbind = client.post(
        f"/api/v1/admin/activation-codes/{bound_code['id']}/unbind",
        json={"reason": "客户更换设备"},
        headers=auth_headers,
    )
    assert unbind.status_code == 200, unbind.text
    assert unbind.json()["code"]["status"] == "available"
    assert unbind.json()["code"]["bound_device"] is None

    stale_login = client.post(
        "/api/v1/client/login",
        headers={"Authorization": f"Bearer {activation_body['license_token']}"},
    )
    assert stale_login.status_code == 403
    assert "已失效" in stale_login.json()["detail"]

    devices_after = client.get("/api/v1/admin/devices", headers=auth_headers).json()
    assert devices_after[0]["bound_code"] is None

    revoked_status = client.post(
        "/api/v1/client/status",
        json={"activation_code": first_code, "machine_id": MACHINE_A["machine_id"]},
    )
    assert revoked_status.status_code == 200
    assert revoked_status.json()["status"] == "revoked"
    assert revoked_status.json()["is_active"] is False

    # The unbind is a revocation for the original device: it must not silently
    # claim the now-available code again.
    revoked_reactivation = _activate(client, first_code, MACHINE_A)
    assert revoked_reactivation.status_code == 403
    assert "管理员解绑" in revoked_reactivation.json()["detail"]

    # The released code can be bound to a different machine.
    rebound = _activate(client, first_code, MACHINE_B)
    assert rebound.status_code == 200
    assert rebound.json()["machine_id"] == MACHINE_B["machine_id"]

    # The original device cannot reuse the token after the code moved.
    stale_device_login = client.post(
        "/api/v1/client/login",
        headers={"Authorization": f"Bearer {activation_body['license_token']}"},
    )
    assert stale_device_login.status_code == 403

    dashboard_after = client.get("/api/v1/admin/dashboard", headers=auth_headers).json()
    assert dashboard_after["stats"]["bound_codes"] == 1
    assert dashboard_after["stats"]["total_devices"] == 2
    actions = [event["action"] for event in dashboard_after["recent_events"]]
    assert "unbound" in actions
    assert "bound" in actions


def test_unbind_revokes_original_device_and_allows_new_code(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers)
    assert _activate(client, code, MACHINE_A).status_code == 200

    codes = client.get("/api/v1/admin/activation-codes", headers=auth_headers).json()
    code_id = next(item["id"] for item in codes if item["code"] == code)
    unbind = client.post(
        f"/api/v1/admin/activation-codes/{code_id}/unbind",
        json={"reason": "撤销原设备授权"},
        headers=auth_headers,
    )
    assert unbind.status_code == 200

    blocked = _activate(client, code, MACHINE_A)
    assert blocked.status_code == 403
    assert "管理员解绑" in blocked.json()["detail"]

    # Another device can still receive the released code.
    assert _activate(client, code, MACHINE_B).status_code == 200

    # A new code explicitly issued by the admin can reauthorize the original device.
    replacement = _create_code(client, auth_headers)
    reauthorized = _activate(client, replacement, MACHINE_A)
    assert reauthorized.status_code == 200
    assert reauthorized.json()["activation_code"] == replacement


def test_allow_rebind_clears_original_device_revocation(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers, "允许重绑测试")
    assert _activate(client, code, MACHINE_A).status_code == 200

    codes = client.get("/api/v1/admin/activation-codes", headers=auth_headers).json()
    item = next(entry for entry in codes if entry["code"] == code)
    code_id = item["id"]
    assert item["revoked_devices"] == []

    unbind = client.post(
        f"/api/v1/admin/activation-codes/{code_id}/unbind",
        json={"reason": "测试解除限制"},
        headers=auth_headers,
    )
    assert unbind.status_code == 200

    revoked_item = next(
        entry
        for entry in client.get("/api/v1/admin/activation-codes", headers=auth_headers).json()
        if entry["id"] == code_id
    )
    assert len(revoked_item["revoked_devices"]) == 1
    assert revoked_item["revoked_devices"][0]["machine_id"] == MACHINE_A["machine_id"]

    allowed = client.post(
        f"/api/v1/admin/activation-codes/{code_id}/allow-rebind",
        headers=auth_headers,
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["revoked_devices"] == []

    status = client.post(
        "/api/v1/client/status",
        json={"activation_code": code, "machine_id": MACHINE_A["machine_id"]},
    )
    assert status.json()["status"] == "available"

    rebound = _activate(client, code, MACHINE_A)
    assert rebound.status_code == 200

    dashboard = client.get("/api/v1/admin/dashboard", headers=auth_headers).json()
    actions = [event["action"] for event in dashboard["recent_events"]]
    assert "rebind_allowed" in actions


def test_allow_rebind_from_device_clears_original_device_revocation(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers, "设备页解除限制")
    assert _activate(client, code, MACHINE_A).status_code == 200

    codes = client.get("/api/v1/admin/activation-codes", headers=auth_headers).json()
    code_id = next(entry["id"] for entry in codes if entry["code"] == code)
    client.post(
        f"/api/v1/admin/activation-codes/{code_id}/unbind",
        json={"reason": "设备页测试"},
        headers=auth_headers,
    )

    devices = client.get("/api/v1/admin/devices", headers=auth_headers).json()
    device = next(item for item in devices if item["machine_id"] == MACHINE_A["machine_id"])
    assert len(device["revoked_codes"]) == 1
    assert device["revoked_codes"][0]["code"] == code

    allowed = client.post(
        f"/api/v1/admin/devices/{device['id']}/allow-rebind",
        headers=auth_headers,
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["revoked_codes"] == []

    status = client.post(
        "/api/v1/client/status",
        json={"activation_code": code, "machine_id": MACHINE_A["machine_id"]},
    )
    assert status.json()["status"] == "available"
    assert _activate(client, code, MACHINE_A).status_code == 200

    dashboard = client.get("/api/v1/admin/dashboard", headers=auth_headers).json()
    actions = [event["action"] for event in dashboard["recent_events"]]
    assert "rebind_allowed" in actions


def test_disabled_code_is_rejected_and_can_be_enabled(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers, "停用测试")
    codes = client.get("/api/v1/admin/activation-codes", headers=auth_headers).json()
    code_id = next(item["id"] for item in codes if item["code"] == code)

    disabled = client.post(
        f"/api/v1/admin/activation-codes/{code_id}/status",
        json={"status": "disabled"},
        headers=auth_headers,
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["status"] == "disabled"

    status = client.post(
        "/api/v1/client/status",
        json={"activation_code": code, "machine_id": MACHINE_A["machine_id"]},
    )
    assert status.status_code == 200
    assert status.json()["status"] == "disabled"

    rejected = _activate(client, code, MACHINE_A)
    assert rejected.status_code == 403
    assert "停用" in rejected.json()["detail"]

    enabled = client.post(
        f"/api/v1/admin/activation-codes/{code_id}/status",
        json={"status": "available"},
        headers=auth_headers,
    )
    assert enabled.status_code == 200
    assert enabled.json()["status"] == "available"

    dashboard = client.get("/api/v1/admin/dashboard", headers=auth_headers).json()
    actions = [event["action"] for event in dashboard["recent_events"]]
    assert "disabled" in actions
    assert "enabled" in actions

    activated = _activate(client, code, MACHINE_A)
    assert activated.status_code == 200

    cannot_disable_bound = client.post(
        f"/api/v1/admin/activation-codes/{code_id}/status",
        json={"status": "disabled"},
        headers=auth_headers,
    )
    assert cannot_disable_bound.status_code == 409
    assert "先解绑" in cannot_disable_bound.json()["detail"]


def test_status_variants(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers)

    available = client.post(
        "/api/v1/client/status",
        json={"activation_code": code, "machine_id": MACHINE_A["machine_id"]},
    )
    assert available.status_code == 200
    assert available.json()["status"] == "available"
    assert available.json()["is_active"] is False

    assert _activate(client, code, MACHINE_A).status_code == 200

    occupied = client.post(
        "/api/v1/client/status",
        json={"activation_code": code, "machine_id": MACHINE_B["machine_id"]},
    )
    assert occupied.status_code == 200
    assert occupied.json()["status"] == "bound_to_other"

    other_code = _create_code(client, auth_headers)
    machine_conflict = client.post(
        "/api/v1/client/status",
        json={"activation_code": other_code, "machine_id": MACHINE_A["machine_id"]},
    )
    assert machine_conflict.status_code == 200
    assert machine_conflict.json()["status"] == "machine_has_other_code"

    unknown = client.post(
        "/api/v1/client/status",
        json={"activation_code": "LIC-NOTFOUND", "machine_id": MACHINE_A["machine_id"]},
    )
    assert unknown.status_code == 404


def test_activation_rejects_unknown_code(client: TestClient) -> None:
    response = _activate(client, "LIC-UNKNOWN-0000", MACHINE_A)

    assert response.status_code == 404
    detail = response.json()["detail"]
    assert "无效" in detail
    assert "不存在" not in detail


def test_unbind_requires_an_active_binding(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers)
    codes = client.get("/api/v1/admin/activation-codes", headers=auth_headers).json()
    code_id = next(item["id"] for item in codes if item["code"] == code)

    response = client.post(
        f"/api/v1/admin/activation-codes/{code_id}/unbind",
        json={},
        headers=auth_headers,
    )

    assert response.status_code == 409
    assert "未绑定" in response.json()["detail"]

    missing = client.post(
        "/api/v1/admin/activation-codes/999999/unbind",
        json={},
        headers=auth_headers,
    )
    assert missing.status_code == 404
