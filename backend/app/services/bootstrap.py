from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import hash_password
from app.models import Admin

logger = logging.getLogger(__name__)


async def seed_admin(session: AsyncSession, settings: Settings) -> None:
    """Create the initial administrator once. Never overwrite an existing password."""

    existing = await session.scalar(select(Admin).where(Admin.username == settings.admin_username))
    if existing is not None:
        return

    admin = Admin(
        username=settings.admin_username,
        password_hash=hash_password(settings.admin_password.get_secret_value()),
    )
    session.add(admin)
    await session.commit()
    logger.info("Initial administrator %r created.", settings.admin_username)
