from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, cast

from app.models import ActivationCode, ActivationEvent, Device
from app.schemas import (
    ActivationCodeRead,
    ActivationEventRead,
    BoundCodeBrief,
    DeviceBrief,
    DeviceRead,
    RevokedCodeBrief,
    RevokedDeviceRead,
)


def _is_online(last_seen_at: datetime, now: datetime, threshold_seconds: int) -> bool:
    return last_seen_at >= now - timedelta(seconds=threshold_seconds)


def device_brief(device: Device, *, now: datetime, threshold_seconds: int) -> DeviceBrief:
    return DeviceBrief(
        id=device.id,
        machine_id=device.machine_id,
        machine_name=device.machine_name,
        os_info=device.os_info,
        is_online=_is_online(device.last_seen_at, now, threshold_seconds),
        last_seen_at=device.last_seen_at,
    )


def activation_code_read(
    code: ActivationCode,
    *,
    now: datetime,
    threshold_seconds: int,
) -> ActivationCodeRead:
    bound_device = code.bound_device
    return ActivationCodeRead(
        id=code.id,
        code=code.code,
        status=code.status,  # type: ignore[arg-type]
        note=code.note,
        bound_at=code.bound_at,
        expires_at=code.expires_at,
        is_expired=code.expires_at is not None and code.expires_at <= now,
        created_at=code.created_at,
        bound_device=(
            device_brief(bound_device, now=now, threshold_seconds=threshold_seconds)
            if bound_device is not None
            else None
        ),
        revoked_devices=[
            RevokedDeviceRead(
                id=revocation.id,
                machine_id=revocation.machine_id,
                machine_name=revocation.machine_name,
                reason=revocation.reason,
                revoked_at=revocation.revoked_at,
            )
            for revocation in sorted(
                code.revocations,
                key=lambda item: item.revoked_at,
                reverse=True,
            )
        ],
    )


def device_read(device: Device, *, now: datetime, threshold_seconds: int) -> DeviceRead:
    bound_code = device.bound_code
    return DeviceRead(
        id=device.id,
        machine_id=device.machine_id,
        machine_name=device.machine_name,
        os_info=device.os_info,
        first_seen_at=device.first_seen_at,
        last_seen_at=device.last_seen_at,
        is_online=_is_online(device.last_seen_at, now, threshold_seconds),
        bound_code=(
            BoundCodeBrief(
                id=bound_code.id,
                code=bound_code.code,
                note=bound_code.note,
                bound_at=bound_code.bound_at,
            )
            if bound_code is not None and bound_code.bound_at is not None
            else None
        ),
        revoked_codes=[
            RevokedCodeBrief(
                id=revocation.id,
                code_id=revocation.activation_code_id,
                code=revocation.code_value,
                reason=revocation.reason,
                revoked_at=revocation.revoked_at,
            )
            for revocation in sorted(
                device.revocations,
                key=lambda item: item.revoked_at,
                reverse=True,
            )
        ],
    )


def event_read(event: ActivationEvent) -> ActivationEventRead:
    allowed = {"bound", "unbound", "disabled", "enabled", "rebind_allowed"}
    action = cast(
        Literal["bound", "unbound", "disabled", "enabled", "rebind_allowed"],
        event.action if event.action in allowed else "bound",
    )
    return ActivationEventRead(
        id=event.id,
        code_value=event.code_value,
        machine_id=event.machine_id,
        machine_name=event.machine_name,
        action=action,
        actor=event.actor,
        detail=event.detail,
        created_at=event.created_at,
    )
