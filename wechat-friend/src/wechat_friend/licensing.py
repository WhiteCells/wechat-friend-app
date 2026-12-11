"""客户端授权 SDK：登录前向服务端核验一机一码状态。

客户端启动时按以下顺序调用服务端，任何一步失败都不允许进入主程序：

1. ``POST /client/status``    查询当前激活状态；
2. ``POST /client/activate``  首次绑定或刷新短时 License Token；
3. ``POST /client/login``     使用短时凭证做登录放行校验。

License Token 只保存在内存中，不落盘；每次启动都会重新走完整流程，因此管理员
解绑后客户端无法依靠本地缓存继续使用。
"""

from __future__ import annotations

import hashlib
import os
import platform
import uuid
from dataclasses import dataclass
from typing import Any

import httpx

DEFAULT_SERVER_URL = "http://127.0.0.1:8000/api/v1"
SERVER_URL_ENV = "WECHAT_FRIEND_LICENSE_URL"
REQUEST_TIMEOUT = httpx.Timeout(10.0, connect=5.0)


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


def default_server_url() -> str:
    return os.getenv(SERVER_URL_ENV, DEFAULT_SERVER_URL).strip().rstrip("/")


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

    def __init__(
        self,
        *,
        server_url: str,
        machine_id: str,
        machine_name: str,
        os_name: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        base_url = server_url.strip().rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise LicenseError("授权服务地址必须以 http:// 或 https:// 开头")
        self.server_url = base_url
        self.machine_id = machine_id
        self.machine_name = machine_name
        self.os_name = os_name
        self._transport = transport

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

    def check_status(self, activation_code: str) -> ActivationCheck:
        with self._client() as client:
            body = self._post(
                client,
                "/client/status",
                {
                    "activation_code": activation_code,
                    "machine_id": self.machine_id,
                },
            )
        return ActivationCheck(
            status=str(body.get("status", "")),
            is_active=bool(body.get("is_active", False)),
            message=str(body.get("message", "")),
        )

    def authorize(self, activation_code: str) -> LicenseSession:
        """每次登录前调用：状态查询、绑定/刷新、登录放行三步缺一不可。"""

        code = activation_code.strip().upper()
        if not code:
            raise LicenseError("请输入激活码")

        with self._client() as client:
            status = self._post(
                client,
                "/client/status",
                {"activation_code": code, "machine_id": self.machine_id},
            )
            state = str(status.get("status", ""))
            if state not in {"active", "available"}:
                message = str(status.get("message") or "当前设备无法使用该激活码")
                raise LicenseError(message, 409)

            activation = self._post(
                client,
                "/client/activate",
                {
                    "activation_code": code,
                    "machine_id": self.machine_id,
                    "machine_name": self.machine_name,
                    "os_info": self.os_name,
                },
            )
            if activation.get("login_allowed") is not True:
                raise LicenseError("激活未通过，请联系管理员")
            token = activation.get("license_token")
            if not isinstance(token, str) or not token:
                raise LicenseError("授权服务未返回有效凭证")

            login = self._post(client, "/client/login", token=token)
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
