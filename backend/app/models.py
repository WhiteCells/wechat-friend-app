from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, TypeDecorator, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, utcnow


class UTCDateTime(TypeDecorator[datetime]):
    """Persist UTC timestamps and always return timezone-aware datetimes."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: object) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: object) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC)


class ActivationStatus(StrEnum):
    AVAILABLE = "available"
    BOUND = "bound"
    DISABLED = "disabled"


class ActivationEventAction(StrEnum):
    BOUND = "bound"
    UNBOUND = "unbound"
    DISABLED = "disabled"
    ENABLED = "enabled"
    REBIND_ALLOWED = "rebind_allowed"


class Admin(Base):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    machine_name: Mapped[str] = mapped_column(String(128))
    os_info: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)

    bound_code: Mapped[ActivationCode | None] = relationship(
        back_populates="bound_device",
        lazy="selectin",
        uselist=False,
    )
    revocations: Mapped[list[ActivationRevocation]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
    )

    @property
    def is_bound(self) -> bool:
        return self.bound_code is not None


class ActivationCode(Base):
    __tablename__ = "activation_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    status: Mapped[str] = mapped_column(
        String(16), default=ActivationStatus.AVAILABLE.value, index=True
    )
    note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    bound_device_id: Mapped[int | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
        index=True,
    )
    bound_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)

    bound_device: Mapped[Device | None] = relationship(
        back_populates="bound_code",
        lazy="selectin",
    )
    revocations: Mapped[list[ActivationRevocation]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
    )

    __table_args__ = (Index("ix_activation_codes_status_created", "status", "created_at"),)


class ActivationEvent(Base):
    __tablename__ = "activation_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    activation_code_id: Mapped[int | None] = mapped_column(
        ForeignKey("activation_codes.id", ondelete="SET NULL"), nullable=True
    )
    code_value: Mapped[str] = mapped_column(String(64))
    machine_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    machine_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    action: Mapped[str] = mapped_column(String(16), index=True)
    actor: Mapped[str] = mapped_column(String(64))
    detail: Mapped[str | None] = mapped_column(Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)


class ActivationRevocation(Base):
    """管理员解绑后，禁止原设备自动重新占用同一枚激活码。"""

    __tablename__ = "activation_revocations"

    id: Mapped[int] = mapped_column(primary_key=True)
    activation_code_id: Mapped[int] = mapped_column(
        ForeignKey("activation_codes.id", ondelete="CASCADE"),
        index=True,
    )
    device_id: Mapped[int] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"),
        index=True,
    )
    code_value: Mapped[str] = mapped_column(String(64))
    machine_id: Mapped[str] = mapped_column(String(128))
    machine_name: Mapped[str] = mapped_column(String(128))
    reason: Mapped[str | None] = mapped_column(Text(), nullable=True)
    revoked_by: Mapped[str] = mapped_column(String(64))
    revoked_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)

    __table_args__ = (
        UniqueConstraint(
            "activation_code_id",
            "device_id",
            name="uq_activation_revocation_code_device",
        ),
        Index("ix_activation_revocations_machine_code", "machine_id", "activation_code_id"),
    )
