from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import Settings
from app.core.signing import LicenseSigner

ALGORITHM = "HS256"
LICENSE_ALGORITHM = "EdDSA"
ADMIN_TOKEN_TYPE = "admin"
LICENSE_TOKEN_TYPE = "license"

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def _encode(claims: dict[str, Any], secret: str) -> str:
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def create_admin_token(admin_id: int, username: str, settings: Settings) -> tuple[str, int]:
    expires_in = settings.admin_token_expire_minutes * 60
    now = datetime.now(UTC)
    token = _encode(
        {
            "sub": str(admin_id),
            "username": username,
            "type": ADMIN_TOKEN_TYPE,
            "iat": now,
            "exp": now + timedelta(seconds=expires_in),
        },
        settings.jwt_secret.get_secret_value(),
    )
    return token, expires_in


def create_license_token(
    *,
    machine_id: str,
    code_id: int,
    code_value: str,
    settings: Settings,
    signer: LicenseSigner,
) -> tuple[str, int]:
    """License Token 由服务端私钥签名，客户端可用内置公钥离线验签。"""

    expires_in = settings.license_token_expire_minutes * 60
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": machine_id,
            "code_id": code_id,
            "code": code_value,
            "type": LICENSE_TOKEN_TYPE,
            "iat": now,
            "exp": now + timedelta(seconds=expires_in),
        },
        signer.private_key,
        algorithm=LICENSE_ALGORITHM,
    )
    return token, expires_in


def decode_license_token(token: str, *, signer: LicenseSigner) -> dict[str, Any]:
    payload = jwt.decode(token, signer.public_key, algorithms=[LICENSE_ALGORITHM])
    if payload.get("type") != LICENSE_TOKEN_TYPE:
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload


def decode_token(token: str, *, secret: str, expected_type: str) -> dict[str, Any]:
    payload = jwt.decode(token, secret, algorithms=[ALGORITHM])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload
