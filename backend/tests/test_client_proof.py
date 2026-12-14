from __future__ import annotations

import hashlib
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app.core.signing import verify_proof

NONCE = "backend-proof-test-nonce-0001"
MACHINE = {
    "machine_id": "PC-PROOF-001",
    "machine_name": "签名校验工作站",
    "os_info": "Windows 11 Pro",
}


def _create_code(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/api/v1/admin/activation-codes",
        json={"count": 1, "note": "签名测试"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["items"][0]["code"]


def _activate(client: TestClient, code: str, nonce: str = NONCE) -> dict:
    response = client.post(
        "/api/v1/client/activate",
        json={"activation_code": code, **MACHINE, "client_nonce": nonce},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_status_response_carries_verifiable_proof(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers)
    signer = client.app.state.signing

    response = client.post(
        "/api/v1/client/status",
        json={
            "activation_code": code,
            "machine_id": MACHINE["machine_id"],
            "client_nonce": NONCE,
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    payload = verify_proof(body["proof"], signer.public_key)

    assert payload["v"] == 1
    assert payload["kind"] == "status"
    assert payload["nonce"] == NONCE
    assert payload["activation_code"] == code
    assert payload["machine_id"] == MACHINE["machine_id"]
    assert payload["decision"] == {
        "status": body["status"],
        "is_active": body["is_active"],
        "message": body["message"],
    }
    assert payload["exp"] > int(time.time())
    assert payload["exp"] - payload["iat"] == 120


def test_tampered_proof_is_rejected(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers)
    signer = client.app.state.signing
    body = client.post(
        "/api/v1/client/status",
        json={
            "activation_code": code,
            "machine_id": MACHINE["machine_id"],
            "client_nonce": NONCE,
        },
    ).json()

    body["proof"]["payload"]["decision"]["status"] = "active"

    with pytest.raises(ValueError, match="签名校验失败"):
        verify_proof(body["proof"], signer.public_key)


def test_activation_proof_and_license_token_bind_machine_and_code(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers)
    signer = client.app.state.signing

    body = _activate(client, code)
    payload = verify_proof(body["proof"], signer.public_key)

    assert payload["kind"] == "activate"
    assert payload["nonce"] == NONCE
    assert payload["decision"]["login_allowed"] is True
    assert (
        payload["decision"]["license_token_sha256"]
        == hashlib.sha256(body["license_token"].encode("utf-8")).hexdigest()
    )

    claims = jwt.decode(body["license_token"], signer.public_key, algorithms=["EdDSA"])
    assert claims["type"] == "license"
    assert claims["sub"] == MACHINE["machine_id"]
    assert claims["code"] == code
    assert claims["exp"] > time.time()


def test_login_proof_echoes_nonce_and_binding(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers)
    signer = client.app.state.signing
    token = _activate(client, code)["license_token"]

    response = client.post(
        "/api/v1/client/login",
        json={"client_nonce": NONCE},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    payload = verify_proof(body["proof"], signer.public_key)
    assert payload["kind"] == "login"
    assert payload["nonce"] == NONCE
    assert payload["decision"]["login_allowed"] is True
    assert payload["decision"]["machine_id"] == MACHINE["machine_id"]
    assert payload["decision"]["activation_code"] == code


def test_token_signed_by_another_key_is_rejected(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    code = _create_code(client, auth_headers)
    forged = jwt.encode(
        {
            "sub": MACHINE["machine_id"],
            "code_id": 1,
            "code": code,
            "type": "license",
            "iat": int(time.time()),
            "exp": int(time.time()) + 300,
        },
        Ed25519PrivateKey.generate(),
        algorithm="EdDSA",
    )

    response = client.post(
        "/api/v1/client/login",
        json={"client_nonce": NONCE},
        headers={"Authorization": f"Bearer {forged}"},
    )

    assert response.status_code == 401
