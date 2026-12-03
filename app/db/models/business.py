from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Moscow")
    currency: Mapped[str] = mapped_column(String(3), default="RUB")
    admin_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    slot_step_min: Mapped[int] = mapped_column(Integer, default=30)
    buffer_min: Mapped[int] = mapped_column(Integer, default=15)
    booking_horizon_days: Mapped[int] = mapped_column(Integer, default=60)
    lead_time_min: Mapped[int] = mapped_column(Integer, default=120)
    cancellation_hours: Mapped[int] = mapped_column(Integer, default=2)
    max_active_bookings: Mapped[int] = mapped_column(Integer, default=3)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    staff: Mapped[list[Staff]] = relationship(back_populates="business")
    services: Mapped[list[Service]] = relationship(back_populates="business")
    admin_users: Mapped[list[AdminUser]] = relationship(back_populates="business")
