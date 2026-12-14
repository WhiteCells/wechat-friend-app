"""客户端授权 SDK：登录前向服务端核验一机一码状态。

客户端启动时按以下顺序调用服务端，任何一步失败都不允许进入主程序：

1. ``POST /client/status``    查询当前激活状态；
2. ``POST /client/activate``  首次绑定或刷新短时 License Token；
3. ``POST /client/login``     使用短时凭证做登录放行校验。

每个响应都必须是服务端用 Ed25519 私钥签名的文档（``proof``）。客户端内置公钥，
签名、随机数（nonce）、激活码、设备指纹、有效期全部校验通过才放行，因此伪造
服务端、反向代理或中间人都无法靠“返回一个正常值”骗过客户端。License Token
还会在本地用同一把公钥离线验签，确认绑定的是本机且未过期。

License Token 只保存在内存中，不落盘；每次启动都会重新走完整流程，因此管理员
解绑后客户端无法依靠本地缓存继续使用。
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import platform
import secrets
import sys
import time
import uuid
from dataclasses import dataclass
from typing import Any

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

# release 构建固定使用的授权服务地址。发布前改成正式 HTTPS 地址并重新打包；
# 打包后的客户端不再读取用户配置或环境变量中的地址。
FIXED_SERVER_URL = "http://127.0.0.1:8000/api/v1"
SERVER_URL_ENV = "WECHAT_FRIEND_LICENSE_URL"
DEV_FLAG_ENV = "WECHAT_FRIEND_DEV"
RELEASE_FLAG_ENV = "WECHAT_FRIEND_RELEASE"
REQUEST_TIMEOUT = httpx.Timeout(10.0, connect=5.0)

# 服务端 APP_LICENSE_SIGNING_PRIVATE_KEY 对应的公钥（32 字节，base64url）。
# 默认值由开发用 APP_LICENSE_TOKEN_SECRET 派生；更换服务端密钥后必须同步更新，
# 可用 backend/scripts/license_keys.py 生成并打印。
SERVER_PUBLIC_KEY = "Eh9kGNYPwVOch_bYAMLTRssAXuiAgrSRUYXyVJ91vYg"
SERVER_PUBLIC_KEY_ID = "v1"

PROOF_VERSION = 1
CLOCK_SKEW_SECONDS = 60
MAX_PROOF_LIFETIME_SECONDS = 600

_NONCE_BYTES = 32


class LicenseError(RuntimeError):
    """服务端拒绝授权或客户端无法连接授权服务。"""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True, slots=True)
class ActivationCheck:
    status: str
    is_active: bool
    message: str


@dataclass(frozen=True, slots=True)
class LicenseSession:
    activation_code: str
    machine_id: str
    machine_name: str
    license_token: str
    expires_in: int
    verified_at: str


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


def custom_server_allowed() -> bool:
    """只有开发构建可以改授权服务地址；打包后的 release 固定使用内置地址。"""

    if _env_flag(RELEASE_FLAG_ENV):
        return False
    if getattr(sys, "frozen", False):
        # 打包后仍允许开发者用显式开关做私有化调试，普通用户不受影响。
        return _env_flag(DEV_FLAG_ENV)
    return True


def default_server_url() -> str:
    """开发构建下的默认地址；环境变量只对开发构建生效。"""

    return os.getenv(SERVER_URL_ENV, FIXED_SERVER_URL).strip().rstrip("/")


def resolve_server_url() -> str:
    """返回实际要连接的地址：release 永远用内置常量，开发构建才看环境变量。"""

    if not custom_server_allowed():
        return FIXED_SERVER_URL
    return default_server_url()


def machine_name() -> str:
    return platform.node().strip() or "Windows 客户端"


def os_info() -> str:
    system = platform.system().strip() or "Windows"
    release = platform.release().strip()
    architecture = platform.machine().strip()
    return " ".join(part for part in (system, release, architecture) if part)


def machine_fingerprint() -> str:
    """生成稳定且不可逆的设备指纹；优先使用 Windows MachineGuid。"""

    parts = [platform.node(), platform.machine(), str(uuid.getnode())]
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Cryptography",
            0,
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ) as key:
            machine_guid, _ = winreg.QueryValueEx(key, "MachineGuid")
        parts.insert(0, str(machine_guid))
    except (ImportError, OSError):
        pass

    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest().upper()
    return f"WF-{digest[:32]}"


def _b64url_decode(text: str) -> bytes:
    value = text.strip()
    if not value:
        raise ValueError("base64url 内容为空")
    padding = "=" * (-len(value) % 4)
    try:
        return base64.urlsafe_b64decode(value + padding)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("base64url 内容不合法") from exc


def _canonical_json(value: Any) -> bytes:
    """必须与服务端 app/core/signing.py 的 canonical_json 完全一致。"""

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _load_public_key(value: str) -> Ed25519PublicKey:
    raw = _b64url_decode(value)
    if len(raw) != 32:
        raise ValueError("Ed25519 公钥必须是 32 字节")
    return Ed25519PublicKey.from_public_bytes(raw)


def _error_detail(payload: Any) -> str:
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str):
            return detail
        if isinstance(detail, list):
            messages: list[str] = []
            for item in detail:
                if isinstance(item, dict) and "msg" in item:
                    messages.append(str(item["msg"]))
                else:
                    messages.append(str(item))
            if messages:
                return "；".join(messages)
    return ""


class LicenseClient:
    """不依赖 GUI 的授权 API 客户端，方便单元测试和复用。"""

    _MIRRORED_FIELDS = (
        "status",
        "is_active",
        "login_allowed",
        "activation_code",
        "machine_id",
        "message",
    )

    def __init__(
        self,
        *,
        server_url: str,
        machine_id: str,
        machine_name: str,
        os_name: str,
        transport: httpx.BaseTransport | None = None,
        server_public_key: str | None = None,
    ) -> None:
        base_url = server_url.strip().rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise LicenseError("授权服务地址必须以 http:// 或 https:// 开头")
        if not custom_server_allowed() and base_url != FIXED_SERVER_URL.rstrip("/"):
            raise LicenseError("当前版本只允许连接内置的授权服务地址")
        self.server_url = base_url
        self.machine_id = machine_id
        self.machine_name = machine_name
        self.os_name = os_name
        self._transport = transport
        # 仅测试/自建环境显式传入；正式客户端固定使用内置公钥。
        try:
            self._public_key = _load_public_key(server_public_key or SERVER_PUBLIC_KEY)
        except ValueError as error:
            raise LicenseError(f"客户端内置的授权公钥无效：{error}") from error

    def _client(self) -> httpx.Client:
        return httpx.Client(
            timeout=REQUEST_TIMEOUT,
            transport=self._transport,
            trust_env=False,
            headers={
                "Accept": "application/json",
                "User-Agent": "wechat-friend-license/1.0",
            },
        )

    def _post(
        self,
        client: httpx.Client,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        token: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {token}"} if token else None
        try:
            response = client.post(
                f"{self.server_url}{path}",
                json=payload,
                headers=headers,
            )
        except httpx.HTTPError as error:
            raise LicenseError(f"无法连接授权服务：{error}") from error

        try:
            body = response.json()
        except ValueError:
            body = None

        if not response.is_success:
            detail = _error_detail(body) or f"授权服务返回 HTTP {response.status_code}"
            raise LicenseError(detail, response.status_code)
        if not isinstance(body, dict):
            raise LicenseError("授权服务返回了无法识别的数据")
        return body

    # ------------------------------------------------------------------
    # 签名校验
    # ------------------------------------------------------------------

    def _verify_proof(
        self,
        body: dict[str, Any],
        *,
        kind: str,
        code: str,
        nonce: str,
    ) -> dict[str, Any]:
        """校验服务端签名文档，并返回其中签名过的结论。"""

        proof = body.get("proof")
        if not isinstance(proof, dict):
            raise LicenseError("授权服务未提供签名证明，拒绝通过（可能是伪造的服务端）")

        payload = proof.get("payload")
        signature = proof.get("signature")
        key_id = proof.get("key_id")
        if not isinstance(payload, dict) or not isinstance(signature, str) or not key_id:
            raise LicenseError("授权服务的签名证明不完整，拒绝通过")

        if str(key_id) != SERVER_PUBLIC_KEY_ID:
            raise LicenseError("授权服务使用了客户端不认识的签名密钥")

        try:
            signature_bytes = _b64url_decode(signature)
        except ValueError as error:
            raise LicenseError("授权服务的签名编码无效") from error
        try:
            self._public_key.verify(signature_bytes, _canonical_json(payload))
        except InvalidSignature as error:
            raise LicenseError("授权服务签名校验失败，拒绝通过（可能是伪造的服务端）") from error

        now = int(time.time())
        if payload.get("v") != PROOF_VERSION or payload.get("kind") != kind:
            raise LicenseError("授权服务的签名文档类型不正确")
        if payload.get("nonce") != nonce:
            raise LicenseError("授权响应与本次请求不匹配（疑似重放或被代理篡改）")
        if payload.get("activation_code") != code:
            raise LicenseError("授权响应中的激活码与本机输入不一致")
        if payload.get("machine_id") != self.machine_id:
            raise LicenseError("授权响应绑定的设备与本机不一致")

        issued_at = payload.get("iat")
        expires_at = payload.get("exp")
        if not isinstance(issued_at, int) or not isinstance(expires_at, int):
            raise LicenseError("授权响应的签名有效期缺失")
        if expires_at + CLOCK_SKEW_SECONDS < now:
            raise LicenseError("授权响应已过期，请检查本机时间后重试")
        if issued_at - CLOCK_SKEW_SECONDS > now:
            raise LicenseError("授权响应的时间戳异常，请检查本机时间")
        if expires_at - issued_at > MAX_PROOF_LIFETIME_SECONDS:
            raise LicenseError("授权响应的签名有效期异常")

        decision = payload.get("decision")
        if not isinstance(decision, dict):
            raise LicenseError("授权响应缺少签名过的结论")
        for field in self._MIRRORED_FIELDS:
            if field in decision and field in body and body[field] != decision[field]:
                raise LicenseError("授权服务返回的数据与签名内容不一致")
        return decision

    def _verify_license_token(self, token: str, *, code: str) -> dict[str, Any]:
        """本地离线校验 License Token：EdDSA 签名、设备绑定、激活码与有效期。"""

        parts = token.split(".")
        if len(parts) != 3:
            raise LicenseError("授权凭证格式不正确")
        header_segment, payload_segment, signature_segment = parts

        try:
            header = json.loads(_b64url_decode(header_segment))
            claims = json.loads(_b64url_decode(payload_segment))
            signature_bytes = _b64url_decode(signature_segment)
        except (ValueError, UnicodeDecodeError) as error:
            raise LicenseError("授权凭证内容无法解析") from error

        if not isinstance(header, dict) or header.get("alg") != "EdDSA":
            raise LicenseError("授权凭证的签名算法不受信任")
        try:
            self._public_key.verify(
                signature_bytes,
                f"{header_segment}.{payload_segment}".encode("ascii"),
            )
        except InvalidSignature as error:
            raise LicenseError("授权凭证签名无效，拒绝通过") from error

        if not isinstance(claims, dict):
            raise LicenseError("授权凭证的载荷无法解析")
        if claims.get("type") != "license":
            raise LicenseError("授权凭证类型不正确")
        if claims.get("sub") != self.machine_id:
            raise LicenseError("授权凭证绑定的设备与本机不一致")
        if str(claims.get("code", "")).upper() != code:
            raise LicenseError("授权凭证中的激活码与本次输入不一致")

        now = int(time.time())
        issued_at = claims.get("iat")
        expires_at = claims.get("exp")
        if not isinstance(issued_at, int) or not isinstance(expires_at, int):
            raise LicenseError("授权凭证缺少有效期")
        if expires_at + CLOCK_SKEW_SECONDS < now:
            raise LicenseError("授权凭证已过期，请重新获取激活状态")
        if issued_at - CLOCK_SKEW_SECONDS > now:
            raise LicenseError("授权凭证的时间戳异常，请检查本机时间")
        return claims

    # ------------------------------------------------------------------
    # 对外接口
    # ------------------------------------------------------------------

    def check_status(self, activation_code: str) -> ActivationCheck:
        code = activation_code.strip().upper()
        if not code:
            raise LicenseError("请输入激活码")
        nonce = secrets.token_urlsafe(_NONCE_BYTES)
        with self._client() as client:
            body = self._post(
                client,
                "/client/status",
                {
                    "activation_code": code,
                    "machine_id": self.machine_id,
                    "client_nonce": nonce,
                },
            )
        decision = self._verify_proof(body, kind="status", code=code, nonce=nonce)
        return ActivationCheck(
            status=str(decision.get("status", "")),
            is_active=bool(decision.get("is_active", False)),
            message=str(decision.get("message", "")),
        )

    def authorize(self, activation_code: str) -> LicenseSession:
        """每次登录前调用：状态查询、绑定/刷新、登录放行三步缺一不可。"""

        code = activation_code.strip().upper()
        if not code:
            raise LicenseError("请输入激活码")
        nonce = secrets.token_urlsafe(_NONCE_BYTES)

        with self._client() as client:
            status_body = self._post(
                client,
                "/client/status",
                {"activation_code": code, "machine_id": self.machine_id, "client_nonce": nonce},
            )
            status = self._verify_proof(status_body, kind="status", code=code, nonce=nonce)
            state = str(status.get("status", ""))
            if state not in {"active", "available"}:
                message = str(status.get("message") or "当前设备无法使用该激活码")
                raise LicenseError(message, 409)

            activation_body = self._post(
                client,
                "/client/activate",
                {
                    "activation_code": code,
                    "machine_id": self.machine_id,
                    "machine_name": self.machine_name,
                    "os_info": self.os_name,
                    "client_nonce": nonce,
                },
            )
            activation = self._verify_proof(activation_body, kind="activate", code=code, nonce=nonce)
            if activation.get("login_allowed") is not True:
                raise LicenseError("激活未通过，请联系管理员")

            token = activation_body.get("license_token")
            if not isinstance(token, str) or not token:
                raise LicenseError("授权服务未返回有效凭证")
            digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
            if activation.get("license_token_sha256") != digest:
                raise LicenseError("授权凭证与签名内容不一致，拒绝通过")
            self._verify_license_token(token, code=code)

            login_body = self._post(
                client,
                "/client/login",
                {"client_nonce": nonce},
                token=token,
            )
            login = self._verify_proof(login_body, kind="login", code=code, nonce=nonce)
            if login.get("login_allowed") is not True:
                raise LicenseError("登录授权校验未通过，请联系管理员")

        return LicenseSession(
            activation_code=str(login.get("activation_code") or code),
            machine_id=str(login.get("machine_id") or self.machine_id),
            machine_name=str(login.get("machine_name") or self.machine_name),
            license_token=token,
            expires_in=int(activation.get("expires_in") or 0),
            verified_at=str(login.get("server_time") or ""),
        )
