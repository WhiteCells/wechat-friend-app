from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app.core.config import Settings, get_settings
from app.core.signing import LicenseSigner
from app.database import Database
from app.routers import admin, auth, client
from app.schemas import HealthResponse
from app.services.bootstrap import seed_admin
from app.services.errors import DomainError

logger = logging.getLogger(__name__)
APP_VERSION = "0.1.0"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    database = Database(settings.database_url)
    signer = LicenseSigner.from_settings(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await database.create_all()
        async with database.session_factory() as session:
            await seed_admin(session, settings)
        if (
            settings.environment != "test"
            and settings.admin_password.get_secret_value() == "Admin@12345"
        ):
            logger.warning(
                "Using the default administrator password. "
                "Set APP_ADMIN_PASSWORD before deployment."
            )
        logger.info(
            "License proof signing key id=%s public_key=%s source=%s",
            signer.key_id,
            signer.public_key_b64url,
            signer.source,
        )
        if settings.environment == "production" and signer.source != "env":
            logger.warning(
                "License proofs use a key derived from APP_LICENSE_TOKEN_SECRET. "
                "Set APP_LICENSE_SIGNING_PRIVATE_KEY and ship the matching public key "
                "with the desktop client."
            )
        yield
        await database.dispose()

    app = FastAPI(
        title="机器授权控制台 API",
        description=(
            "一机一码的设备授权服务。管理端负责激活码、设备占线与解绑，"
            "客户端在每次登录前必须重新校验激活状态。"
        ),
        version=APP_VERSION,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.db = database
    app.state.signing = signer

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        return RedirectResponse(url="/docs")

    @app.get(f"{settings.api_prefix}/health", response_model=HealthResponse, tags=["系统"])
    async def health() -> HealthResponse:
        return HealthResponse(status="ok", service="activation-service", version=APP_VERSION)

    app.include_router(auth.router, prefix=settings.api_prefix)
    app.include_router(admin.router, prefix=settings.api_prefix)
    app.include_router(client.router, prefix=settings.api_prefix)
    return app


app = create_app()
