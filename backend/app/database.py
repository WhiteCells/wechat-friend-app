from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime

from fastapi import Request
from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


def _ensure_activation_code_columns(connection: Connection) -> None:
    """轻量兼容迁移：为已存在的库补上后加的列（当前仅 expires_at）。"""

    inspector = inspect(connection)
    if "activation_codes" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("activation_codes")}
    if "expires_at" not in columns:
        connection.execute(text("ALTER TABLE activation_codes ADD COLUMN expires_at DATETIME NULL"))


class Database:
    """Owns the MySQL async engine and session factory for one app instance."""

    def __init__(self, url: str) -> None:
        parsed = make_url(url)
        if not parsed.drivername.startswith("mysql"):
            raise ValueError(
                "This service requires MySQL. "
                "Use a URL such as mysql+aiomysql://user:password@host:3306/database"
            )

        self.engine: AsyncEngine = create_async_engine(
            url,
            pool_pre_ping=True,
            pool_recycle=1800,
            pool_size=10,
            max_overflow=20,
        )
        self.session_factory = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def create_all(self) -> None:
        # Importing models registers every table on Base.metadata.
        from app import models  # noqa: F401

        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await connection.run_sync(_ensure_activation_code_columns)

    async def dispose(self) -> None:
        await self.engine.dispose()


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.db.session_factory() as session:
        yield session
