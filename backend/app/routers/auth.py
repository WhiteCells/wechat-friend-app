from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from app.core.security import create_admin_token, verify_password
from app.database import utcnow
from app.dependencies import AdminDep, SessionDep
from app.models import Admin
from app.schemas import AdminLoginRequest, AdminRead, TokenResponse

router = APIRouter(prefix="/admin/auth", tags=["管理员认证"])


@router.post("/login", response_model=TokenResponse, summary="管理员登录")
async def login(
    payload: AdminLoginRequest,
    request: Request,
    session: SessionDep,
) -> TokenResponse:
    admin = await session.scalar(select(Admin).where(Admin.username == payload.username))
    if admin is None or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    admin.last_login_at = utcnow()
    await session.commit()

    settings = request.app.state.settings
    token, expires_in = create_admin_token(admin.id, admin.username, settings)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        admin=AdminRead.model_validate(admin),
    )


@router.get("/me", response_model=AdminRead, summary="获取当前管理员")
async def me(admin: AdminDep) -> Admin:
    return admin
