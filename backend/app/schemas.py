from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str


# ---------------------------------------------------------------------------
# Admin authentication
# ---------------------------------------------------------------------------


class AdminLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("username")
    @classmethod
    def strip_username(cls, value: str) -> str:
        return value.strip()


class AdminRead(ORMModel):
    id: int
    username: str
    created_at: datetime
    last_login_at: datetime | None


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    admin: AdminRead


# ---------------------------------------------------------------------------
# Admin: dashboard and activation codes
# ---------------------------------------------------------------------------


class DashboardStats(BaseModel):
    total_codes: int
    available_codes: int
    bound_codes: int
    disabled_codes: int
    total_devices: int
    online_devices: int
    offline_devices: int
    occupancy_rate: float


class ActivationEventRead(ORMModel):
    id: int
    code_value: str
    machine_id: str | None
    machine_name: str | None
    action: Literal["bound", "unbound", "disabled", "enabled", "rebind_allowed"]
    actor: str
    detail: str | None
    created_at: datetime


class DashboardResponse(BaseModel):
    stats: DashboardStats
    recent_events: list[ActivationEventRead]
    generated_at: datetime


class DeviceBrief(BaseModel):
    id: int
    machine_id: str
    machine_name: str
    os_info: str | None
    is_online: bool
    last_seen_at: datetime


class BoundCodeBrief(BaseModel):
    id: int
    code: str
    note: str | None
    bound_at: datetime


class RevokedCodeBrief(BaseModel):
    id: int
    code_id: int
    code: str
    reason: str | None
    revoked_at: datetime


class RevokedDeviceRead(BaseModel):
    id: int
    machine_id: str
    machine_name: str
    reason: str | None
    revoked_at: datetime


class ActivationCodeRead(BaseModel):
    id: int
    code: str
    status: Literal["available", "bound", "disabled"]
    note: str | None
    bound_at: datetime | None
    created_at: datetime
    bound_device: DeviceBrief | None
    revoked_devices: list[RevokedDeviceRead]


class DeviceRead(BaseModel):
    id: int
    machine_id: str
    machine_name: str
    os_info: str | None
    first_seen_at: datetime
    last_seen_at: datetime
    is_online: bool
    bound_code: BoundCodeBrief | None
    revoked_codes: list[RevokedCodeBrief]


class ActivationCodeCreateRequest(BaseModel):
    count: int = Field(default=1, ge=1, le=100)
    note: str | None = Field(default=None, max_length=200)
    custom_code: str | None = Field(default=None, min_length=4, max_length=64)

    @field_validator("note", "custom_code")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("custom_code")
    @classmethod
    def normalize_custom_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.upper()
        allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-")
        if not set(normalized).issubset(allowed):
            raise ValueError("自定义激活码只能包含英文字母、数字和连字符")
        return normalized

    @model_validator(mode="after")
    def validate_custom_code_count(self) -> ActivationCodeCreateRequest:
        if self.custom_code and self.count != 1:
            raise ValueError("使用自定义激活码时，创建数量必须为 1")
        return self


class CreatedCodesResponse(BaseModel):
    items: list[ActivationCodeRead]
    count: int


class UnbindRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=200)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class ActivationCodeStatusRequest(BaseModel):
    status: Literal["available", "disabled"]


class UnbindResponse(BaseModel):
    message: str
    code: ActivationCodeRead


# ---------------------------------------------------------------------------
# Client activation flow
# ---------------------------------------------------------------------------


class ClientActivateRequest(BaseModel):
    activation_code: str = Field(min_length=1, max_length=64)
    machine_id: str = Field(min_length=3, max_length=128)
    machine_name: str = Field(min_length=1, max_length=128)
    os_info: str | None = Field(default=None, max_length=255)

    @field_validator("activation_code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("machine_id", "machine_name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("字段不能为空")
        return stripped

    @field_validator("os_info")
    @classmethod
    def strip_os_info(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class ClientStatusRequest(BaseModel):
    activation_code: str = Field(min_length=1, max_length=64)
    machine_id: str = Field(min_length=3, max_length=128)

    @field_validator("activation_code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("machine_id")
    @classmethod
    def strip_machine_id(cls, value: str) -> str:
        return value.strip()


class ClientStatusResponse(BaseModel):
    activation_code: str
    machine_id: str
    status: Literal[
        "active",
        "available",
        "bound_to_other",
        "machine_has_other_code",
        "revoked",
        "disabled",
    ]
    is_active: bool
    message: str


class ActivationSuccessResponse(BaseModel):
    status: Literal["active"] = "active"
    activation_code: str
    machine_id: str
    machine_name: str
    bound_at: datetime
    license_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    login_allowed: Literal[True] = True


class ClientLoginResponse(BaseModel):
    login_allowed: Literal[True] = True
    machine_id: str
    machine_name: str
    activation_code: str
    server_time: datetime
