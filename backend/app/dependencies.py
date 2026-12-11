from __future__ import annotations

from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import ADMIN_TOKEN_TYPE, LICENSE_TOKEN_TYPE, decode_token
from app.database import get_session
from app.models import Admin

admin_bearer = HTTPBearer(auto_error=False, scheme_name="AdminBearer")
license_bearer = HTTPBearer(auto_error=False, scheme_name="LicenseBearer")

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def _credentials_error(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_admin(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(admin_bearer)],
    session: SessionDep,
) -> Admin:
    if credentials is None:
        raise _credentials_error("请先登录管理员账号")

    settings = request.app.state.settings
    try:
        payload = decode_token(
            credentials.credentials,
            secret=settings.jwt_secret.get_secret_value(),
            expected_type=ADMIN_TOKEN_TYPE,
        )
        admin_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
        raise _credentials_error("登录状态无效或已过期") from exc

    admin = await session.get(Admin, admin_id)
    if admin is None:
        raise _credentials_error("管理员账号不存在")
    return admin


AdminDep = Annotated[Admin, Depends(get_current_admin)]


async def get_license_payload(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(license_bearer)],
) -> dict[str, Any]:
    if credentials is None:
        raise _credentials_error("缺少授权凭证，请先获取激活状态")

    settings = request.app.state.settings
    try:
        return decode_token(
            credentials.credentials,
            secret=settings.license_token_secret.get_secret_value(),
            expected_type=LICENSE_TOKEN_TYPE,
        )
    except jwt.PyJWTError as exc:
        raise _credentials_error("授权凭证无效或已过期，请重新获取激活状态") from exc


LicensePayloadDep = Annotated[dict[str, Any], Depends(get_license_payload)]
