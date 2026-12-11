"""客户端授权 SDK 测试：不访问真实服务端，使用 httpx MockTransport。"""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from wechat_friend.licensing import (
    LicenseClient,
    LicenseError,
    default_server_url,
    machine_fingerprint,
)

BASE_URL = "http://license.test/api/v1"


def _json_response(status_code: int, payload: dict) -> httpx.Response:
    return httpx.Response(status_code, json=payload)


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> LicenseClient:
    return LicenseClient(
        server_url=BASE_URL,
        machine_id="WF-TEST-MACHINE-0001",
        machine_name="测试工作站",
        os_name="Windows 11 x64",
        transport=httpx.MockTransport(handler),
    )


def test_authorize_requires_status_activation_and_login_in_order() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        path = request.url.path
        if path.endswith("/client/status"):
            payload = json.loads(request.content)
            assert payload == {
                "activation_code": "LIC-TEST-0001",
                "machine_id": "WF-TEST-MACHINE-0001",
            }
            return _json_response(
                200,
                {
                    "status": "available",
                    "is_active": False,
                    "message": "激活码尚未绑定",
                },
            )
        if path.endswith("/client/activate"):
            payload = json.loads(request.content)
            assert payload["machine_name"] == "测试工作站"
            assert payload["os_info"] == "Windows 11 x64"
            return _json_response(
                200,
                {
                    "status": "active",
                    "activation_code": "LIC-TEST-0001",
                    "machine_id": "WF-TEST-MACHINE-0001",
                    "machine_name": "测试工作站",
                    "license_token": "signed-license-token",
                    "expires_in": 300,
                    "login_allowed": True,
                },
            )
        if path.endswith("/client/login"):
            assert request.headers["authorization"] == "Bearer signed-license-token"
            return _json_response(
                200,
                {
                    "login_allowed": True,
                    "machine_id": "WF-TEST-MACHINE-0001",
                    "machine_name": "测试工作站",
                    "activation_code": "LIC-TEST-0001",
                    "server_time": "2026-12-11T00:00:00Z",
                },
            )
        raise AssertionError(f"Unexpected request: {request.url}")

    session = _client(handler).authorize("lic-test-0001")

    assert [request.url.path for request in requests] == [
        "/api/v1/client/status",
        "/api/v1/client/activate",
        "/api/v1/client/login",
    ]
    assert session.activation_code == "LIC-TEST-0001"
    assert session.license_token == "signed-license-token"
    assert session.machine_name == "测试工作站"


def test_authorize_stops_when_code_belongs_to_another_machine() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _json_response(
            200,
            {
                "status": "bound_to_other",
                "is_active": False,
                "message": "激活码已被其他设备占用，请联系管理员解绑",
            },
        )

    with pytest.raises(LicenseError, match="其他设备占用"):
        _client(handler).authorize("LIC-TEST-0001")

    assert calls == 1


def test_authorize_stops_when_code_was_disabled() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _json_response(
            200,
            {
                "status": "disabled",
                "is_active": False,
                "message": "激活码已被管理员停用，请联系管理员",
            },
        )

    with pytest.raises(LicenseError, match="停用"):
        _client(handler).authorize("LIC-TEST-0001")

    assert calls == 1


def test_authorize_stops_when_device_was_unbound_by_admin() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _json_response(
            200,
            {
                "status": "revoked",
                "is_active": False,
                "message": "该设备已被管理员解绑，不能自动重新绑定此激活码",
            },
        )

    with pytest.raises(LicenseError, match="管理员解绑"):
        _client(handler).authorize("LIC-TEST-0001")

    assert calls == 1


def test_authorize_surfaces_server_conflict_detail() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/client/status"):
            return _json_response(
                200,
                {"status": "active", "is_active": True, "message": "可以登录"},
            )
        return _json_response(
            409,
            {"detail": "激活码已绑定到其他设备，请联系管理员解绑"},
        )

    with pytest.raises(LicenseError) as error:
        _client(handler).authorize("LIC-TEST-0001")

    assert error.value.status_code == 409
    assert "其他设备" in str(error.value)


def test_network_error_is_reported_as_license_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(LicenseError, match="无法连接授权服务"):
        _client(handler).authorize("LIC-TEST-0001")


def test_default_server_url_allows_environment_override(monkeypatch) -> None:
    monkeypatch.setenv("WECHAT_FRIEND_LICENSE_URL", "https://license.example.com/api/v1/")
    assert default_server_url() == "https://license.example.com/api/v1"


def test_machine_fingerprint_is_stable_and_readable() -> None:
    fingerprint = machine_fingerprint()

    assert fingerprint == machine_fingerprint()
    assert fingerprint.startswith("WF-")
    assert len(fingerprint) == 35
