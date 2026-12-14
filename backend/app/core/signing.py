"""Ed25519 签名：客户端授权证明与 License Token。

``/client/*`` 的每个响应都带一份签名文档（``proof``）。桌面客户端内置公钥，
只有持有对应私钥的服务端才能生成可通过校验的响应，因此“随便一个返回正常值的
服务端”无法再骗过客户端。

私钥来源：

* ``APP_LICENSE_SIGNING_PRIVATE_KEY``：32 字节 Ed25519 种子（base64url），推荐
  生产使用，可用 ``python scripts/license_keys.py generate`` 生成；
* 未配置时由 ``APP_LICENSE_TOKEN_SECRET`` 经 SHA-256 派生，方便开发与测试，但
  生产环境必须把派生出的公钥同步写进客户端。
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

from app.core.config import Settings

PROOF_VERSION = 1
DEFAULT_KEY_ID = "v1"
DEFAULT_PROOF_TTL_SECONDS = 120


def b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def b64url_decode(text: str) -> bytes:
    value = text.strip()
    if not value:
        raise ValueError("base64url 内容为空")
    padding = "=" * (-len(value) % 4)
    try:
        return base64.urlsafe_b64decode(value + padding)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("base64url 内容不合法") from exc


def canonical_json(value: Mapping[str, Any]) -> bytes:
    """签名与验签共用的稳定字节序列，客户端必须逐字节复现。"""

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def derive_seed(secret: str) -> bytes:
    """把任意长度的密钥材料确定性派生为 32 字节 Ed25519 种子。"""

    return hashlib.sha256(secret.encode("utf-8")).digest()


def generate_keypair() -> tuple[str, str]:
    """生成新的 (私钥种子, 公钥)，均为 base64url 编码。"""

    key = Ed25519PrivateKey.generate()
    seed = key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return b64url_encode(seed), b64url_encode(public)


def load_public_key(value: str) -> Ed25519PublicKey:
    raw = b64url_decode(value)
    if len(raw) != 32:
        raise ValueError("Ed25519 公钥必须是 32 字节")
    return Ed25519PublicKey.from_public_bytes(raw)


class LicenseSigner:
    """服务端授权签名器；进程内复用一个实例。"""

    def __init__(
        self,
        private_key: Ed25519PrivateKey,
        *,
        key_id: str = DEFAULT_KEY_ID,
        source: str = "derived",
    ) -> None:
        self._private_key = private_key
        self.public_key = private_key.public_key()
        self.key_id = key_id
        self.source = source

    @classmethod
    def from_settings(cls, settings: Settings) -> LicenseSigner:
        configured = settings.license_signing_private_key
        raw = configured.get_secret_value().strip() if configured is not None else ""
        if raw:
            try:
                seed = b64url_decode(raw)
            except ValueError as exc:
                raise ValueError("APP_LICENSE_SIGNING_PRIVATE_KEY 不是合法的 base64url") from exc
            if len(seed) != 32:
                raise ValueError("APP_LICENSE_SIGNING_PRIVATE_KEY 必须是 32 字节 Ed25519 种子")
            return cls(
                Ed25519PrivateKey.from_private_bytes(seed),
                key_id=settings.license_signing_key_id,
                source="env",
            )

        seed = derive_seed(settings.license_token_secret.get_secret_value())
        return cls(
            Ed25519PrivateKey.from_private_bytes(seed),
            key_id=settings.license_signing_key_id,
            source="license_token_secret",
        )

    @property
    def private_key(self) -> Ed25519PrivateKey:
        return self._private_key

    @property
    def public_key_b64url(self) -> str:
        raw = self.public_key.public_bytes(Encoding.Raw, PublicFormat.Raw)
        return b64url_encode(raw)

    def sign(self, data: bytes) -> str:
        return b64url_encode(self._private_key.sign(data))

    def build_proof(
        self,
        *,
        kind: str,
        nonce: str | None,
        activation_code: str,
        machine_id: str,
        decision: Mapping[str, Any],
        ttl_seconds: int = DEFAULT_PROOF_TTL_SECONDS,
    ) -> dict[str, Any]:
        issued_at = int(datetime.now(UTC).timestamp())
        payload: dict[str, Any] = {
            "v": PROOF_VERSION,
            "kind": kind,
            "nonce": nonce or "",
            "iat": issued_at,
            "exp": issued_at + ttl_seconds,
            "activation_code": activation_code,
            "machine_id": machine_id,
            "decision": dict(decision),
        }
        return {
            "key_id": self.key_id,
            "payload": payload,
            "signature": self.sign(canonical_json(payload)),
        }


def verify_proof(proof: Mapping[str, Any], public_key: Ed25519PublicKey) -> dict[str, Any]:
    """验签并返回签名文档；仅供服务端自测/排障使用。"""

    payload = proof.get("payload")
    signature = proof.get("signature")
    if not isinstance(payload, Mapping) or not isinstance(signature, str):
        raise ValueError("签名数据不完整")
    try:
        public_key.verify(b64url_decode(signature), canonical_json(payload))
    except InvalidSignature as exc:
        raise ValueError("签名校验失败") from exc
    return dict(payload)
