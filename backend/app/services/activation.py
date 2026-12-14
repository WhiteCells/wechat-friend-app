from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    ActivationCode,
    ActivationEvent,
    ActivationEventAction,
    ActivationRevocation,
    ActivationStatus,
    Device,
)
from app.services.errors import (
    ActivationConflictError,
    ActivationForbiddenError,
    ActivationNotFoundError,
)


@dataclass(frozen=True, slots=True)
class ActivationOutcome:
    activation_code: str
    code_id: int
    machine_id: str
    machine_name: str
    bound_at: datetime
    already_bound: bool


@dataclass(frozen=True, slots=True)
class ActivationState:
    status: Literal[
        "active",
        "available",
        "bound_to_other",
        "machine_has_other_code",
        "revoked",
        "disabled",
        "expired",
    ]
    is_active: bool
    message: str


def is_code_expired(code: ActivationCode, now: datetime) -> bool:
    return code.expires_at is not None and code.expires_at <= now


async def _find_code(session: AsyncSession, code_value: str) -> ActivationCode | None:
    return await session.scalar(
        select(ActivationCode)
        .where(ActivationCode.code == code_value)
        .options(selectinload(ActivationCode.bound_device))
    )


async def _find_device(session: AsyncSession, machine_id: str) -> Device | None:
    return await session.scalar(select(Device).where(Device.machine_id == machine_id))


async def _machine_has_other_code(session: AsyncSession, device_id: int) -> bool:
    return (
        await session.scalar(
            select(ActivationCode.id).where(ActivationCode.bound_device_id == device_id)
        )
        is not None
    )


async def _is_revoked(session: AsyncSession, *, code_id: int, device_id: int) -> bool:
    return (
        await session.scalar(
            select(ActivationRevocation.id).where(
                ActivationRevocation.activation_code_id == code_id,
                ActivationRevocation.device_id == device_id,
            )
        )
        is not None
    )


async def activate_machine(
    session: AsyncSession,
    *,
    activation_code: str,
    machine_id: str,
    machine_name: str,
    os_info: str | None,
    now: datetime,
) -> ActivationOutcome:
    code = await _find_code(session, activation_code)
    if code is None:
        raise ActivationNotFoundError("激活码无效，请核对后重试")
    if is_code_expired(code, now):
        raise ActivationForbiddenError("激活码已过期，请联系管理员更换新码")

    device = await _find_device(session, machine_id)
    if device is None:
        device = Device(
            machine_id=machine_id,
            machine_name=machine_name,
            os_info=os_info,
            first_seen_at=now,
            last_seen_at=now,
        )
        session.add(device)
        await session.flush()
    else:
        device.machine_name = machine_name
        if os_info:
            device.os_info = os_info
        device.last_seen_at = now

    if code.bound_device_id is not None:
        if code.bound_device_id == device.id:
            await session.commit()
            return ActivationOutcome(
                activation_code=code.code,
                code_id=code.id,
                machine_id=device.machine_id,
                machine_name=device.machine_name,
                bound_at=code.bound_at or now,
                already_bound=True,
            )
        raise ActivationConflictError("激活码已绑定到其他设备，请联系管理员解绑")

    if code.status == ActivationStatus.DISABLED.value:
        raise ActivationForbiddenError("激活码已被管理员停用，请联系管理员")

    if await _is_revoked(session, code_id=code.id, device_id=device.id):
        raise ActivationForbiddenError(
            "该设备已被管理员解绑，不能自动重新绑定此激活码，请联系管理员签发新的激活码"
        )

    if await _machine_has_other_code(session, device.id):
        raise ActivationConflictError("该设备已绑定其他激活码，一个设备只能绑定一个激活码")

    result = await session.execute(
        update(ActivationCode)
        .where(
            ActivationCode.id == code.id,
            ActivationCode.status == ActivationStatus.AVAILABLE.value,
            ActivationCode.bound_device_id.is_(None),
        )
        .values(
            status=ActivationStatus.BOUND.value,
            bound_device_id=device.id,
            bound_at=now,
            updated_at=now,
        )
    )
    if result.rowcount != 1:
        await session.rollback()
        raise ActivationConflictError("激活码刚刚被其他设备占用，请刷新后重试")

    session.add(
        ActivationEvent(
            activation_code_id=code.id,
            code_value=code.code,
            machine_id=device.machine_id,
            machine_name=device.machine_name,
            action=ActivationEventAction.BOUND.value,
            actor="client",
            detail=f"设备 {device.machine_name} 首次激活并完成绑定",
        )
    )

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ActivationConflictError("绑定冲突，该设备或激活码已被占用") from exc

    return ActivationOutcome(
        activation_code=code.code,
        code_id=code.id,
        machine_id=device.machine_id,
        machine_name=device.machine_name,
        bound_at=now,
        already_bound=False,
    )


async def get_activation_state(
    session: AsyncSession,
    *,
    activation_code: str,
    machine_id: str,
    now: datetime,
) -> ActivationState:
    code = await _find_code(session, activation_code)
    if code is None:
        raise ActivationNotFoundError("激活码无效，请核对后重试")
    if is_code_expired(code, now):
        return ActivationState(
            status="expired",
            is_active=False,
            message="激活码已过期，请联系管理员续期或签发新激活码",
        )

    device = await _find_device(session, machine_id)
    if code.bound_device_id is not None:
        if device is not None and code.bound_device_id == device.id:
            device.last_seen_at = now
            await session.commit()
            return ActivationState(
                status="active",
                is_active=True,
                message="激活状态有效，可以登录",
            )
        return ActivationState(
            status="bound_to_other",
            is_active=False,
            message="激活码已被其他设备占用，请联系管理员解绑",
        )

    if code.status == ActivationStatus.DISABLED.value:
        return ActivationState(
            status="disabled",
            is_active=False,
            message="激活码已被管理员停用，请联系管理员",
        )

    if device is not None and await _is_revoked(session, code_id=code.id, device_id=device.id):
        return ActivationState(
            status="revoked",
            is_active=False,
            message="该设备已被管理员解绑，不能自动重新绑定此激活码",
        )

    if device is not None and await _machine_has_other_code(session, device.id):
        return ActivationState(
            status="machine_has_other_code",
            is_active=False,
            message="该设备已绑定其他激活码，一个设备只能绑定一个激活码",
        )

    return ActivationState(
        status="available",
        is_active=False,
        message="激活码尚未绑定，可进行首次激活",
    )


async def verify_license_login(
    session: AsyncSession,
    *,
    code_id: int,
    machine_id: str,
    now: datetime,
) -> ActivationOutcome:
    """Re-check the live database binding; a previously issued token is not enough."""

    code = await session.scalar(
        select(ActivationCode)
        .where(ActivationCode.id == code_id)
        .options(selectinload(ActivationCode.bound_device))
    )
    device = await _find_device(session, machine_id)
    if code is not None and is_code_expired(code, now):
        raise ActivationForbiddenError("激活码已过期，请重新获取授权或联系管理员")
    if (
        code is None
        or device is None
        or code.status != ActivationStatus.BOUND.value
        or code.bound_device_id != device.id
    ):
        raise ActivationForbiddenError("激活状态已失效，请重新获取激活状态或联系管理员")

    device.last_seen_at = now
    await session.commit()
    return ActivationOutcome(
        activation_code=code.code,
        code_id=code.id,
        machine_id=device.machine_id,
        machine_name=device.machine_name,
        bound_at=code.bound_at or now,
        already_bound=True,
    )


async def unbind_code(
    session: AsyncSession,
    *,
    code_id: int,
    actor: str,
    reason: str | None,
    now: datetime,
) -> ActivationCode:
    code = await session.scalar(
        select(ActivationCode)
        .where(ActivationCode.id == code_id)
        .options(selectinload(ActivationCode.bound_device))
    )
    if code is None:
        raise ActivationNotFoundError("未找到该激活码")

    device = code.bound_device
    if device is None or code.bound_device_id is None:
        raise ActivationConflictError("该激活码当前未绑定设备，无需解绑")

    code.bound_device = None
    code.status = ActivationStatus.AVAILABLE.value
    code.bound_at = None
    code.updated_at = now
    detail = f"管理员 {actor} 手动解绑"
    if reason:
        detail = f"{detail}，原因：{reason}"
    session.add(
        ActivationEvent(
            activation_code_id=code.id,
            code_value=code.code,
            machine_id=device.machine_id,
            machine_name=device.machine_name,
            action=ActivationEventAction.UNBOUND.value,
            actor=actor,
            detail=detail,
        )
    )

    revocation = await session.scalar(
        select(ActivationRevocation).where(
            ActivationRevocation.activation_code_id == code.id,
            ActivationRevocation.device_id == device.id,
        )
    )
    if revocation is None:
        revocation = ActivationRevocation(
            activation_code_id=code.id,
            device_id=device.id,
            code_value=code.code,
            machine_id=device.machine_id,
            machine_name=device.machine_name,
            reason=reason,
            revoked_by=actor,
            revoked_at=now,
        )
        session.add(revocation)
    else:
        revocation.code_value = code.code
        revocation.machine_id = device.machine_id
        revocation.machine_name = device.machine_name
        revocation.reason = reason
        revocation.revoked_by = actor
        revocation.revoked_at = now

    await session.commit()
    return code
