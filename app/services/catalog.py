from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Business, Service, Staff
from app.domain.exceptions import NotFoundError


async def get_business(session: AsyncSession) -> Business:
    result = await session.execute(select(Business).order_by(Business.created_at).limit(1))
    business = result.scalar_one_or_none()
    if business is None:
        raise NotFoundError("Бизнес не настроен. Запустите python -m app.seed.")
    return business


async def get_service(session: AsyncSession, service_id: uuid.UUID) -> Service:
    service = await session.get(Service, service_id)
    if service is None:
        raise NotFoundError("Услуга не найдена.")
    return service


async def get_staff(session: AsyncSession, staff_id: uuid.UUID) -> Staff:
    result = await session.execute(
        select(Staff).where(Staff.id == staff_id).options(selectinload(Staff.services))
    )
    staff = result.scalar_one_or_none()
    if staff is None:
        raise NotFoundError("Мастер не найден.")
    return staff


async def list_services(
    session: AsyncSession,
    business_id: uuid.UUID,
    *,
    active_only: bool = True,
) -> list[Service]:
    query = (
        select(Service)
        .where(Service.business_id == business_id)
        .order_by(Service.sort_order, Service.name)
    )
    if active_only:
        query = query.where(Service.is_active.is_(True))
    result = await session.execute(query)
    return list(result.scalars())


async def list_staff(
    session: AsyncSession,
    business_id: uuid.UUID,
    *,
    active_only: bool = True,
) -> list[Staff]:
    query = (
        select(Staff)
        .where(Staff.business_id == business_id)
        .options(selectinload(Staff.services))
        .order_by(Staff.sort_order, Staff.name)
    )
    if active_only:
        query = query.where(Staff.is_active.is_(True))
    result = await session.execute(query)
    return list(result.scalars())


async def list_staff_for_service(
    session: AsyncSession,
    business_id: uuid.UUID,
    service_id: uuid.UUID,
    *,
    active_only: bool = True,
) -> list[Staff]:
    query = (
        select(Staff)
        .join(Staff.services)
        .where(
            Staff.business_id == business_id,
            Service.id == service_id,
        )
        .options(selectinload(Staff.services))
        .order_by(Staff.sort_order, Staff.name)
    )
    if active_only:
        query = query.where(Staff.is_active.is_(True))
    result = await session.execute(query)
    return list(result.scalars().unique())
