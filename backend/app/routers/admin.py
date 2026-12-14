from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.database import utcnow
from app.dependencies import AdminDep, SessionDep
from app.models import ActivationCode, ActivationEvent, ActivationStatus, Device
from app.schemas import (
    ActivationCodeCreateRequest,
    ActivationCodeRead,
    ActivationCodeStatusRequest,
    CreatedCodesResponse,
    DashboardResponse,
    DashboardStats,
    DeviceRead,
    UnbindRequest,
    UnbindResponse,
)
from app.services.activation import unbind_code
from app.services.codes import (
    allow_code_rebind,
    allow_device_rebind,
    create_activation_codes,
    set_activation_code_status,
)
from app.services.presenters import activation_code_read, device_read, event_read

router = APIRouter(prefix="/admin", tags=["管理后台"])


def _online_cutoff(now: datetime, threshold_seconds: int) -> datetime:
    return now - timedelta(seconds=threshold_seconds)


@router.get("/dashboard", response_model=DashboardResponse, summary="控制台概览")
async def dashboard(
    request: Request,
    session: SessionDep,
    _auth: AdminDep,
) -> DashboardResponse:
    threshold = request.app.state.settings.online_threshold_seconds
    now = utcnow()
    cutoff = _online_cutoff(now, threshold)

    total_codes = await session.scalar(select(func.count()).select_from(ActivationCode)) or 0
    available_codes = (
        await session.scalar(
            select(func.count())
            .select_from(ActivationCode)
            .where(ActivationCode.status == ActivationStatus.AVAILABLE.value)
        )
        or 0
    )
    bound_codes = (
        await session.scalar(
            select(func.count())
            .select_from(ActivationCode)
            .where(ActivationCode.status == ActivationStatus.BOUND.value)
        )
        or 0
    )
    disabled_codes = (
        await session.scalar(
            select(func.count())
            .select_from(ActivationCode)
            .where(ActivationCode.status == ActivationStatus.DISABLED.value)
        )
        or 0
    )
    total_devices = await session.scalar(select(func.count()).select_from(Device)) or 0
    online_devices = (
        await session.scalar(
            select(func.count()).select_from(Device).where(Device.last_seen_at >= cutoff)
        )
        or 0
    )

    events = (
        await session.scalars(
            select(ActivationEvent).order_by(ActivationEvent.created_at.desc()).limit(8)
        )
    ).all()

    return DashboardResponse(
        stats=DashboardStats(
            total_codes=total_codes,
            available_codes=available_codes,
            bound_codes=bound_codes,
            disabled_codes=disabled_codes,
            total_devices=total_devices,
            online_devices=online_devices,
            offline_devices=max(total_devices - online_devices, 0),
            occupancy_rate=round((bound_codes / total_codes) * 100, 1) if total_codes else 0.0,
        ),
        recent_events=[event_read(event) for event in events],
        generated_at=now,
    )


@router.get(
    "/activation-codes",
    response_model=list[ActivationCodeRead],
    summary="激活码列表",
)
async def list_activation_codes(
    request: Request,
    session: SessionDep,
    _auth: AdminDep,
    code_status: Literal["available", "bound", "disabled"] | None = Query(
        default=None, alias="status"
    ),
    q: str | None = Query(default=None, max_length=128),
) -> list[ActivationCodeRead]:
    threshold = request.app.state.settings.online_threshold_seconds
    now = utcnow()

    query = select(ActivationCode).options(selectinload(ActivationCode.bound_device))
    if code_status is not None:
        query = query.where(ActivationCode.status == code_status)
    if q:
        keyword = f"%{q.strip()}%"
        query = query.outerjoin(ActivationCode.bound_device).where(
            or_(
                ActivationCode.code.ilike(keyword),
                ActivationCode.note.ilike(keyword),
                Device.machine_id.ilike(keyword),
                Device.machine_name.ilike(keyword),
            )
        )
    query = query.order_by(ActivationCode.created_at.desc(), ActivationCode.id.desc())

    codes = (await session.scalars(query)).unique().all()
    return [activation_code_read(code, now=now, threshold_seconds=threshold) for code in codes]


@router.post(
    "/activation-codes",
    response_model=CreatedCodesResponse,
    status_code=status.HTTP_201_CREATED,
    summary="新增激活码",
)
async def create_codes(
    payload: ActivationCodeCreateRequest,
    request: Request,
    session: SessionDep,
    _auth: AdminDep,
) -> CreatedCodesResponse:
    threshold = request.app.state.settings.online_threshold_seconds
    now = utcnow()
    codes = await create_activation_codes(
        session,
        count=payload.count,
        note=payload.note,
        custom_code=payload.custom_code,
        now=now,
        expiry_mode=payload.expiry_mode,
        valid_days=payload.valid_days,
        expires_at=payload.expires_at,
    )
    return CreatedCodesResponse(
        items=[activation_code_read(code, now=now, threshold_seconds=threshold) for code in codes],
        count=len(codes),
    )


@router.post(
    "/activation-codes/{code_id}/status",
    response_model=ActivationCodeRead,
    summary="停用或启用激活码",
)
async def update_activation_code_status(
    code_id: int,
    payload: ActivationCodeStatusRequest,
    request: Request,
    session: SessionDep,
    admin: AdminDep,
) -> ActivationCodeRead:
    threshold = request.app.state.settings.online_threshold_seconds
    now = utcnow()
    code = await set_activation_code_status(
        session,
        code_id=code_id,
        new_status=payload.status,
        actor=admin.username,
        now=now,
    )
    return activation_code_read(code, now=now, threshold_seconds=threshold)


@router.post(
    "/activation-codes/{code_id}/allow-rebind",
    response_model=ActivationCodeRead,
    summary="解除原设备重新绑定限制",
)
async def allow_activation_code_rebind(
    code_id: int,
    request: Request,
    session: SessionDep,
    admin: AdminDep,
) -> ActivationCodeRead:
    threshold = request.app.state.settings.online_threshold_seconds
    now = utcnow()
    code = await allow_code_rebind(
        session,
        code_id=code_id,
        actor=admin.username,
        now=now,
    )
    return activation_code_read(code, now=now, threshold_seconds=threshold)


@router.post(
    "/activation-codes/{code_id}/unbind",
    response_model=UnbindResponse,
    summary="手动解绑激活码",
)
async def unbind_activation_code(
    code_id: int,
    payload: UnbindRequest,
    request: Request,
    session: SessionDep,
    admin: AdminDep,
) -> UnbindResponse:
    threshold = request.app.state.settings.online_threshold_seconds
    now = utcnow()
    code = await unbind_code(
        session,
        code_id=code_id,
        actor=admin.username,
        reason=payload.reason,
        now=now,
    )
    return UnbindResponse(
        message="解绑成功，激活码已恢复可用；原设备被禁止自动重绑此激活码",
        code=activation_code_read(code, now=now, threshold_seconds=threshold),
    )


@router.post(
    "/devices/{device_id}/allow-rebind",
    response_model=DeviceRead,
    summary="解除设备的重新绑定限制",
)
async def allow_device_rebind_route(
    device_id: int,
    request: Request,
    session: SessionDep,
    admin: AdminDep,
) -> DeviceRead:
    threshold = request.app.state.settings.online_threshold_seconds
    now = utcnow()
    device = await allow_device_rebind(
        session,
        device_id=device_id,
        actor=admin.username,
        now=now,
    )
    return device_read(device, now=now, threshold_seconds=threshold)


@router.get("/devices", response_model=list[DeviceRead], summary="设备占线列表")
async def list_devices(
    request: Request,
    session: SessionDep,
    _auth: AdminDep,
    q: str | None = Query(default=None, max_length=128),
    online_status: Literal["online", "offline"] | None = Query(default=None, alias="status"),
) -> list[DeviceRead]:
    threshold = request.app.state.settings.online_threshold_seconds
    now = utcnow()
    cutoff = _online_cutoff(now, threshold)

    query = select(Device).options(selectinload(Device.bound_code))
    if q:
        keyword = f"%{q.strip()}%"
        query = query.where(
            or_(
                Device.machine_id.ilike(keyword),
                Device.machine_name.ilike(keyword),
                Device.os_info.ilike(keyword),
            )
        )
    if online_status == "online":
        query = query.where(Device.last_seen_at >= cutoff)
    elif online_status == "offline":
        query = query.where(Device.last_seen_at < cutoff)
    query = query.order_by(Device.last_seen_at.desc(), Device.id.desc())

    devices = (await session.scalars(query)).all()
    return [device_read(device, now=now, threshold_seconds=threshold) for device in devices]
