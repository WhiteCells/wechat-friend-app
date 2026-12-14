from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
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
from app.services.errors import ActivationConflictError, ActivationNotFoundError

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _random_group(length: int = 4) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def generate_code() -> str:
    return f"LIC-{_random_group()}-{_random_group()}-{_random_group()}"


async def create_activation_codes(
    session: AsyncSession,
    *,
    count: int,
    note: str | None,
    custom_code: str | None,
    now: datetime,
    expiry_mode: str = "permanent",
    valid_days: int | None = None,
    expires_at: datetime | None = None,
) -> list[ActivationCode]:
    if expiry_mode == "days":
        if valid_days is None:
            raise ActivationConflictError("按天数过期时必须填写有效天数")
        resolved_expiry: datetime | None = now + timedelta(days=valid_days)
    elif expiry_mode == "date":
        if expires_at is None:
            raise ActivationConflictError("指定日期过期时必须选择到期时间")
        resolved_expiry = (
            expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=UTC)
        ).astimezone(UTC)
        if resolved_expiry <= now:
            raise ActivationConflictError("到期时间必须晚于当前时间")
    else:
        resolved_expiry = None
    if custom_code:
        existing = await session.scalar(
            select(ActivationCode.id).where(ActivationCode.code == custom_code)
        )
        if existing is not None:
            raise ActivationConflictError("该激活码已存在")
        code_values = [custom_code]
    else:
        existing_values = set((await session.scalars(select(ActivationCode.code))).all())
        generated: set[str] = set()
        while len(generated) < count:
            candidate = generate_code()
            if candidate not in existing_values:
                generated.add(candidate)
        code_values = list(generated)

    codes = [
        ActivationCode(code=value, note=note, expires_at=resolved_expiry) for value in code_values
    ]
    session.add_all(codes)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ActivationConflictError("激活码重复，请重试") from exc

    result = await session.execute(
        select(ActivationCode)
        .where(ActivationCode.id.in_([code.id for code in codes]))
        .options(selectinload(ActivationCode.bound_device))
        .order_by(ActivationCode.id)
    )
    return list(result.scalars().all())


async def set_activation_code_status(
    session: AsyncSession,
    *,
    code_id: int,
    new_status: str,
    actor: str,
    now: datetime,
) -> ActivationCode:
    code = await session.scalar(
        select(ActivationCode)
        .where(ActivationCode.id == code_id)
        .options(selectinload(ActivationCode.bound_device))
    )
    if code is None:
        raise ActivationNotFoundError("未找到该激活码")
    if code.bound_device_id is not None:
        raise ActivationConflictError("该激活码已绑定设备，请先解绑后再停用")

    if new_status == ActivationStatus.DISABLED.value:
        code.status = ActivationStatus.DISABLED.value
        action = ActivationEventAction.DISABLED.value
        detail = f"管理员 {actor} 停用激活码"
    else:
        code.status = ActivationStatus.AVAILABLE.value
        action = ActivationEventAction.ENABLED.value
        detail = f"管理员 {actor} 启用激活码"
    code.updated_at = now

    session.add(
        ActivationEvent(
            activation_code_id=code.id,
            code_value=code.code,
            action=action,
            actor=actor,
            detail=detail,
            created_at=now,
        )
    )
    await session.commit()
    return code


async def allow_device_rebind(
    session: AsyncSession,
    *,
    device_id: int,
    actor: str,
    now: datetime,
) -> Device:
    device = await session.scalar(
        select(Device).where(Device.id == device_id).options(selectinload(Device.bound_code))
    )
    if device is None:
        raise ActivationNotFoundError("设备不存在")

    revocations = list(
        (
            await session.scalars(
                select(ActivationRevocation).where(ActivationRevocation.device_id == device.id)
            )
        ).all()
    )
    if not revocations:
        return device

    for revocation in revocations:
        session.add(
            ActivationEvent(
                activation_code_id=revocation.activation_code_id,
                code_value=revocation.code_value,
                machine_id=revocation.machine_id,
                machine_name=revocation.machine_name,
                action=ActivationEventAction.REBIND_ALLOWED.value,
                actor=actor,
                detail=f"管理员 {actor} 允许设备重新绑定激活码 {revocation.code_value}",
                created_at=now,
            )
        )
    await session.execute(
        delete(ActivationRevocation).where(ActivationRevocation.device_id == device.id)
    )
    await session.commit()

    result = await session.execute(
        select(Device)
        .where(Device.id == device.id)
        .options(
            selectinload(Device.bound_code),
            selectinload(Device.revocations),
        )
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()


async def allow_code_rebind(
    session: AsyncSession,
    *,
    code_id: int,
    actor: str,
    now: datetime,
) -> ActivationCode:
    code = await session.scalar(
        select(ActivationCode)
        .where(ActivationCode.id == code_id)
        .options(selectinload(ActivationCode.bound_device))
    )
    if code is None:
        raise ActivationNotFoundError("未找到该激活码")

    revoked_count = (
        await session.scalar(
            select(func.count())
            .select_from(ActivationRevocation)
            .where(ActivationRevocation.activation_code_id == code.id)
        )
        or 0
    )
    if revoked_count == 0:
        return code

    await session.execute(
        delete(ActivationRevocation).where(ActivationRevocation.activation_code_id == code.id)
    )
    session.add(
        ActivationEvent(
            activation_code_id=code.id,
            code_value=code.code,
            action=ActivationEventAction.REBIND_ALLOWED.value,
            actor=actor,
            detail=f"管理员 {actor} 解除了 {revoked_count} 台原设备的重新绑定限制",
            created_at=now,
        )
    )
    await session.commit()

    result = await session.execute(
        select(ActivationCode)
        .where(ActivationCode.id == code.id)
        .options(
            selectinload(ActivationCode.bound_device),
            selectinload(ActivationCode.revocations),
        )
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()
