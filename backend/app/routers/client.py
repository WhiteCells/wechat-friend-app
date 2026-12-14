from __future__ import annotations

import hashlib

from fastapi import APIRouter, Request

from app.core.security import create_license_token
from app.core.signing import LicenseSigner
from app.database import utcnow
from app.dependencies import LicensePayloadDep, SessionDep
from app.schemas import (
    ActivationSuccessResponse,
    ClientActivateRequest,
    ClientLoginRequest,
    ClientLoginResponse,
    ClientStatusRequest,
    ClientStatusResponse,
    LicenseProof,
)
from app.services.activation import (
    activate_machine,
    get_activation_state,
    verify_license_login,
)
from app.services.errors import ActivationForbiddenError

router = APIRouter(prefix="/client", tags=["客户端授权"])


def _signer(request: Request) -> LicenseSigner:
    return request.app.state.signing


@router.post(
    "/activate",
    response_model=ActivationSuccessResponse,
    summary="获取激活状态并绑定设备",
)
async def activate(
    payload: ClientActivateRequest,
    request: Request,
    session: SessionDep,
) -> ActivationSuccessResponse:
    settings = request.app.state.settings
    signer = _signer(request)
    outcome = await activate_machine(
        session,
        activation_code=payload.activation_code,
        machine_id=payload.machine_id,
        machine_name=payload.machine_name,
        os_info=payload.os_info,
        now=utcnow(),
    )
    license_token, expires_in = create_license_token(
        machine_id=outcome.machine_id,
        code_id=outcome.code_id,
        code_value=outcome.activation_code,
        settings=settings,
        signer=signer,
    )
    proof = signer.build_proof(
        kind="activate",
        nonce=payload.client_nonce,
        activation_code=outcome.activation_code,
        machine_id=outcome.machine_id,
        decision={
            "status": "active",
            "machine_name": outcome.machine_name,
            "bound_at": outcome.bound_at.isoformat(),
            "expires_in": expires_in,
            "login_allowed": True,
            "license_token_sha256": hashlib.sha256(license_token.encode("utf-8")).hexdigest(),
        },
        ttl_seconds=settings.license_proof_ttl_seconds,
    )
    return ActivationSuccessResponse(
        activation_code=outcome.activation_code,
        machine_id=outcome.machine_id,
        machine_name=outcome.machine_name,
        bound_at=outcome.bound_at,
        license_token=license_token,
        expires_in=expires_in,
        proof=LicenseProof(**proof),
    )


@router.post(
    "/status",
    response_model=ClientStatusResponse,
    summary="查询设备激活状态",
)
async def status(
    payload: ClientStatusRequest,
    request: Request,
    session: SessionDep,
) -> ClientStatusResponse:
    settings = request.app.state.settings
    signer = _signer(request)
    state = await get_activation_state(
        session,
        activation_code=payload.activation_code,
        machine_id=payload.machine_id,
        now=utcnow(),
    )
    proof = signer.build_proof(
        kind="status",
        nonce=payload.client_nonce,
        activation_code=payload.activation_code,
        machine_id=payload.machine_id,
        decision={
            "status": state.status,
            "is_active": state.is_active,
            "message": state.message,
        },
        ttl_seconds=settings.license_proof_ttl_seconds,
    )
    return ClientStatusResponse(
        activation_code=payload.activation_code,
        machine_id=payload.machine_id,
        status=state.status,
        is_active=state.is_active,
        message=state.message,
        proof=LicenseProof(**proof),
    )


@router.post(
    "/login",
    response_model=ClientLoginResponse,
    summary="客户端登录授权校验",
)
async def login(
    payload: LicensePayloadDep,
    request: Request,
    session: SessionDep,
    body: ClientLoginRequest | None = None,
) -> ClientLoginResponse:
    """This is the gate the client calls immediately before its own login."""

    settings = request.app.state.settings
    signer = _signer(request)
    try:
        code_id = int(payload["code_id"])
        machine_id = str(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise ActivationForbiddenError("授权凭证内容无效，请重新获取激活状态") from None

    outcome = await verify_license_login(
        session,
        code_id=code_id,
        machine_id=machine_id,
        now=utcnow(),
    )
    server_time = utcnow()
    proof = signer.build_proof(
        kind="login",
        nonce=body.client_nonce if body is not None else None,
        activation_code=outcome.activation_code,
        machine_id=outcome.machine_id,
        decision={
            "login_allowed": True,
            "machine_id": outcome.machine_id,
            "machine_name": outcome.machine_name,
            "activation_code": outcome.activation_code,
            "server_time": server_time.isoformat(),
        },
        ttl_seconds=settings.license_proof_ttl_seconds,
    )
    return ClientLoginResponse(
        machine_id=outcome.machine_id,
        machine_name=outcome.machine_name,
        activation_code=outcome.activation_code,
        server_time=server_time,
        proof=LicenseProof(**proof),
    )
