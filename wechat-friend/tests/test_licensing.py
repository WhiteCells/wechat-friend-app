"""客户端授权 SDK 测试：不访问真实服务端，使用 httpx MockTransport。

测试里的“服务端”用一次性 Ed25519 密钥真实签名，因此既能覆盖正常流程，
也能证明伪造服务端 / 重放 / 篡改都会被拒绝。
"""

from __future__ import annotations

import base64
import hashlib
import json
import sys
import time
from collections.abc import Callable

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from wechat_friend.licensing import (
    FIXED_SERVER_URL,
    LicenseClient,
    LicenseError,
    custom_server_allowed,
    default_server_url,
    machine_fingerprint,
    resolve_server_url,
)

BASE_URL = "http://license.test/api/v1"
CODE = "LIC-TEST-0001"
MACHINE = "WF-TEST-MACHINE-0001"
MACHINE_NAME = "测试工作站"

_PRIVATE_KEY = Ed25519PrivateKey.generate()
PUBLIC_KEY = (
    base64.urlsafe_b64encode(_PRIVATE_KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
    .rstrip(b"=")
    .decode("ascii")
)


# ---------------------------------------------------------------------------
# 签名工具（模拟服务端）
# ---------------------------------------------------------------------------


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _canonical(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _proof(
    kind: str,
    *,
    nonce: str,
    decision: dict,
    code: str = CODE,
    machine_id: str = MACHINE,
    ttl: int = 120,
    issued_at: int | None = None,
) -> dict:
    now = int(time.time())
    payload = {
        "v": 1,
        "kind": kind,
        "nonce": nonce,
        "iat": now if issued_at is None else issued_at,
        "exp": (now if issued_at is None else issued_at) + ttl,
        "activation_code": code,
        "machine_id": machine_id,
        "decision": decision,
    }
    return {
        "key_id": "v1",
        "payload": payload,
        "signature": _b64(_PRIVATE_KEY.sign(_canonical(payload))),
    }


def _token(*, code: str = CODE, machine_id: str = MACHINE, ttl: int = 300) -> str:
    now = int(time.time())
    header = _b64(json.dumps({"alg": "EdDSA", "typ": "JWT"}, separators=(",", ":")).encode())
    claims = {
        "sub": machine_id,
        "code_id": 1,
        "code": code,
        "type": "license",
        "iat": now,
        "exp": now + ttl,
    }
    payload = _b64(json.dumps(claims, separators=(",", ":")).encode())
    signature = _b64(_PRIVATE_KEY.sign(f"{header}.{payload}".encode("ascii")))
    return f"{header}.{payload}.{signature}"


def _status_body(request: httpx.Request, *, status: str, is_active: bool, message: str) -> dict:
    payload = json.loads(request.content)
    decision = {"status": status, "is_active": is_active, "message": message}
    return {
        **decision,
        "activation_code": payload["activation_code"],
        "machine_id": payload["machine_id"],
        "proof": _proof(
            "status",
            nonce=payload["client_nonce"],
            decision=decision,
            code=payload["activation_code"],
            machine_id=payload["machine_id"],
        ),
    }


def _activate_body(request: httpx.Request, *, token: str | None = None) -> dict:
    payload = json.loads(request.content)
    license_token = token or _token(code=payload["activation_code"], machine_id=payload["machine_id"])
    decision = {
        "status": "active",
        "machine_name": payload["machine_name"],
        "bound_at": "2026-12-14T00:00:00+00:00",
        "expires_in": 300,
        "login_allowed": True,
        "license_token_sha256": hashlib.sha256(license_token.encode()).hexdigest(),
    }
    return {
        "status": "active",
        "activation_code": payload["activation_code"],
        "machine_id": payload["machine_id"],
        "machine_name": payload["machine_name"],
        "bound_at": decision["bound_at"],
        "license_token": license_token,
        "token_type": "bearer",
        "expires_in": 300,
        "login_allowed": True,
        "proof": _proof(
            "activate",
            nonce=payload["client_nonce"],
            decision=decision,
            code=payload["activation_code"],
            machine_id=payload["machine_id"],
        ),
    }


def _login_body(request: httpx.Request, *, code: str = CODE, machine_id: str = MACHINE) -> dict:
    payload = json.loads(request.content)
    decision = {
        "login_allowed": True,
        "machine_id": machine_id,
        "machine_name": MACHINE_NAME,
        "activation_code": code,
        "server_time": "2026-12-14T00:00:00+00:00",
    }
    return {
        "login_allowed": True,
        "machine_id": machine_id,
        "machine_name": MACHINE_NAME,
        "activation_code": code,
        "server_time": decision["server_time"],
        "proof": _proof(
            "login",
            nonce=payload["client_nonce"],
            decision=decision,
            code=code,
            machine_id=machine_id,
        ),
    }


def _json_response(status_code: int, payload: dict) -> httpx.Response:
    return httpx.Response(status_code, json=payload)


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> LicenseClient:
    return LicenseClient(
        server_url=BASE_URL,
        machine_id=MACHINE,
        machine_name=MACHINE_NAME,
        os_name="Windows 11 x64",
        transport=httpx.MockTransport(handler),
        server_public_key=PUBLIC_KEY,
    )


# ---------------------------------------------------------------------------
# 正常流程
# ---------------------------------------------------------------------------


def test_authorize_requires_status_activation_and_login_in_order() -> None:
    requests: list[httpx.Request] = []
    token = _token()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        path = request.url.path
        if path.endswith("/client/status"):
            payload = json.loads(request.content)
            assert payload["activation_code"] == CODE
            assert payload["machine_id"] == MACHINE
            assert len(payload["client_nonce"]) >= 16
            return _json_response(
                200,
                _status_body(
                    request,
                    status="available",
                    is_active=False,
                    message="激活码尚未绑定",
                ),
            )
        if path.endswith("/client/activate"):
            payload = json.loads(request.content)
            assert payload["machine_name"] == MACHINE_NAME
            assert payload["os_info"] == "Windows 11 x64"
            return _json_response(200, _activate_body(request, token=token))
        if path.endswith("/client/login"):
            assert request.headers["authorization"] == f"Bearer {token}"
            return _json_response(200, _login_body(request))
        raise AssertionError(f"Unexpected request: {request.url}")

    session = _client(handler).authorize("lic-test-0001")

    assert [request.url.path for request in requests] == [
        "/api/v1/client/status",
        "/api/v1/client/activate",
        "/api/v1/client/login",
    ]
    assert session.activation_code == CODE
    assert session.license_token == token
    assert session.machine_name == MACHINE_NAME
    assert session.expires_in == 300

    # 三步复用同一个随机数，服务端签名把它绑定进每份证明。
    nonces = {json.loads(request.content)["client_nonce"] for request in requests}
    assert len(nonces) == 1


def test_check_status_verifies_proof() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(
            200,
            _status_body(request, status="active", is_active=True, message="可以登录"),
        )

    status = _client(handler).check_status(CODE)

    assert status.status == "active"
    assert status.is_active is True
    assert status.message == "可以登录"


# ---------------------------------------------------------------------------
# 安全回归：伪造 / 篡改 / 重放 / 凭证换绑
# ---------------------------------------------------------------------------


def test_fake_server_without_signature_is_rejected() -> None:
    """最初的问题：任何返回正常值的服务端都能通过。现在必须被拒绝。"""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/client/status"):
            return _json_response(
                200,
                {"status": "active", "is_active": True, "message": "OK"},
            )
        if request.url.path.endswith("/client/activate"):
            return _json_response(
                200,
                {
                    "status": "active",
                    "activation_code": CODE,
                    "machine_id": MACHINE,
                    "license_token": "fake-token",
                    "expires_in": 300,
                    "login_allowed": True,
                },
            )
        return _json_response(
            200,
            {"login_allowed": True, "machine_id": MACHINE, "activation_code": CODE},
        )

    with pytest.raises(LicenseError, match="签名"):
        _client(handler).authorize(CODE)


def test_forged_signature_is_rejected() -> None:
    other_key = Ed25519PrivateKey.generate()

    def handler(request: httpx.Request) -> httpx.Response:
        body = _status_body(request, status="active", is_active=True, message="OK")
        payload = body["proof"]["payload"]
        body["proof"]["signature"] = _b64(other_key.sign(_canonical(payload)))
        return _json_response(200, body)

    with pytest.raises(LicenseError, match="签名校验失败"):
        _client(handler).authorize(CODE)


def test_tampered_decision_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = _status_body(request, status="disabled", is_active=False, message="停用")
        body["status"] = "active"  # 顶层字段与已签名结论不一致
        return _json_response(200, body)

    with pytest.raises(LicenseError, match="签名内容不一致"):
        _client(handler).authorize(CODE)


def test_replayed_proof_with_stale_nonce_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = _status_body(request, status="active", is_active=True, message="OK")
        stale_nonce = "stale-nonce-from-another-session"
        body["proof"] = _proof(
            "status",
            nonce=stale_nonce,
            decision={"status": "active", "is_active": True, "message": "OK"},
        )
        return _json_response(200, body)

    with pytest.raises(LicenseError, match="重放"):
        _client(handler).authorize(CODE)


def test_expired_proof_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        decision = {"status": "active", "is_active": True, "message": "OK"}
        body = {
            **decision,
            "activation_code": CODE,
            "machine_id": MACHINE,
            "proof": _proof(
                "status",
                nonce=payload["client_nonce"],
                decision=decision,
                issued_at=int(time.time()) - 3600,
                ttl=60,
            ),
        }
        return _json_response(200, body)

    with pytest.raises(LicenseError, match="已过期"):
        _client(handler).authorize(CODE)


def test_license_token_bound_to_another_machine_is_rejected() -> None:
    token = _token(machine_id="WF-ANOTHER-MACHINE-9999")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/client/status"):
            return _json_response(
                200,
                _status_body(request, status="active", is_active=True, message="OK"),
            )
        if request.url.path.endswith("/client/activate"):
            return _json_response(200, _activate_body(request, token=token))
        raise AssertionError("登录接口不应被调用")

    with pytest.raises(LicenseError, match="设备与本机不一致"):
        _client(handler).authorize(CODE)


def test_swapped_license_token_is_rejected() -> None:
    """证明里绑定了 token 摘要，替换 token 会与签名内容不一致。"""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/client/status"):
            return _json_response(
                200,
                _status_body(request, status="active", is_active=True, message="OK"),
            )
        if request.url.path.endswith("/client/activate"):
            body = _activate_body(request)
            body["license_token"] = _token(code=CODE, machine_id=MACHINE, ttl=299)
            return _json_response(200, body)
        raise AssertionError("登录接口不应被调用")

    with pytest.raises(LicenseError, match="凭证与签名内容不一致"):
        _client(handler).authorize(CODE)


# ---------------------------------------------------------------------------
# 业务性拒绝
# ---------------------------------------------------------------------------


def test_authorize_stops_when_code_belongs_to_another_machine() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _json_response(
            200,
            _status_body(
                request,
                status="bound_to_other",
                is_active=False,
                message="激活码已被其他设备占用，请联系管理员解绑",
            ),
        )

    with pytest.raises(LicenseError, match="其他设备占用"):
        _client(handler).authorize(CODE)

    assert calls == 1


def test_authorize_stops_when_code_was_disabled() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _json_response(
            200,
            _status_body(
                request,
                status="disabled",
                is_active=False,
                message="激活码已被管理员停用，请联系管理员",
            ),
        )

    with pytest.raises(LicenseError, match="停用"):
        _client(handler).authorize(CODE)

    assert calls == 1


def test_authorize_stops_when_code_expired() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _json_response(
            200,
            _status_body(
                request,
                status="expired",
                is_active=False,
                message="激活码已过期，请联系管理员续期或签发新激活码",
            ),
        )

    with pytest.raises(LicenseError, match="过期"):
        _client(handler).authorize(CODE)

    assert calls == 1


def test_authorize_stops_when_device_was_unbound_by_admin() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _json_response(
            200,
            _status_body(
                request,
                status="revoked",
                is_active=False,
                message="该设备已被管理员解绑，不能自动重新绑定此激活码",
            ),
        )

    with pytest.raises(LicenseError, match="管理员解绑"):
        _client(handler).authorize(CODE)

    assert calls == 1


def test_authorize_surfaces_server_conflict_detail() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/client/status"):
            return _json_response(
                200,
                _status_body(request, status="active", is_active=True, message="可以登录"),
            )
        return _json_response(
            409,
            {"detail": "激活码已绑定到其他设备，请联系管理员解绑"},
        )

    with pytest.raises(LicenseError) as error:
        _client(handler).authorize(CODE)

    assert error.value.status_code == 409
    assert "其他设备" in str(error.value)


def test_network_error_is_reported_as_license_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(LicenseError, match="无法连接授权服务"):
        _client(handler).authorize(CODE)


def test_default_server_url_allows_environment_override(monkeypatch) -> None:
    monkeypatch.setenv("WECHAT_FRIEND_LICENSE_URL", "https://license.example.com/api/v1/")
    assert default_server_url() == "https://license.example.com/api/v1"
    assert resolve_server_url() == "https://license.example.com/api/v1"


def test_release_build_ignores_configured_server(monkeypatch) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.delenv("WECHAT_FRIEND_DEV", raising=False)
    monkeypatch.delenv("WECHAT_FRIEND_RELEASE", raising=False)
    monkeypatch.setenv("WECHAT_FRIEND_LICENSE_URL", "https://fake.example.com/api/v1")

    assert custom_server_allowed() is False
    assert resolve_server_url() == FIXED_SERVER_URL

    with pytest.raises(LicenseError, match="内置"):
        LicenseClient(
            server_url="https://fake.example.com/api/v1",
            machine_id=MACHINE,
            machine_name=MACHINE_NAME,
            os_name="Windows 11 x64",
            server_public_key=PUBLIC_KEY,
        )


def test_release_flag_forces_release_behavior_in_source(monkeypatch) -> None:
    monkeypatch.delenv("WECHAT_FRIEND_DEV", raising=False)
    monkeypatch.setenv("WECHAT_FRIEND_RELEASE", "1")

    assert custom_server_allowed() is False
    assert resolve_server_url() == FIXED_SERVER_URL


def test_explicit_dev_flag_still_allows_custom_server(monkeypatch) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("WECHAT_FRIEND_DEV", "1")
    monkeypatch.setenv("WECHAT_FRIEND_LICENSE_URL", "https://staging.example.com/api/v1")

    assert custom_server_allowed() is True
    assert resolve_server_url() == "https://staging.example.com/api/v1"


def test_machine_fingerprint_is_stable_and_readable() -> None:
    fingerprint = machine_fingerprint()

    assert fingerprint == machine_fingerprint()
    assert fingerprint.startswith("WF-")
    assert len(fingerprint) == 35
