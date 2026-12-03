from __future__ import annotations

import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.admin.csrf import require_csrf
from app.admin.deps import require_admin
from app.admin.templates import templates
from app.db.models import Service, Staff
from app.db.session import get_session
from app.services.catalog import get_business

router = APIRouter(prefix="/admin/staff", tags=["admin-staff"], dependencies=[Depends(require_admin)])


async def _services_for_business(session: AsyncSession, business_id: uuid.UUID) -> list[Service]:
    result = await session.execute(
        select(Service)
        .where(Service.business_id == business_id, Service.is_active.is_(True))
        .order_by(Service.sort_order, Service.name)
    )
    return list(result.scalars())


async def _selected_services(
    session: AsyncSession,
    business_id: uuid.UUID,
    service_ids: list[uuid.UUID],
) -> list[Service]:
    if not service_ids:
        return []
    result = await session.execute(
        select(Service).where(
            Service.business_id == business_id,
            Service.id.in_(service_ids),
        )
    )
    return list(result.scalars())


@router.get("")
async def staff_list(request: Request, session: AsyncSession = Depends(get_session)):
    business = await get_business(session)
    result = await session.execute(
        select(Staff)
        .where(Staff.business_id == business.id)
        .options(selectinload(Staff.services))
        .order_by(Staff.sort_order, Staff.name)
    )
    return templates.TemplateResponse(
        request,
        "staff/list.html",
        {
            "business": business,
            "staff_members": list(result.scalars()),
            "services": await _services_for_business(session, business.id),
            "active_page": "staff",
            "message": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


@router.post("")
async def staff_create(
    request: Request,
    name: str = Form(...),
    description: str = Form(""),
    photo_url: str = Form(""),
    service_ids: list[uuid.UUID] = Form(default=[]),
    sort_order: int = Form(0),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    business = await get_business(session)
    staff = Staff(
        business_id=business.id,
        name=name.strip(),
        description=description.strip() or None,
        photo_url=photo_url.strip() or None,
        sort_order=sort_order,
    )
    staff.services = await _selected_services(session, business.id, service_ids)
    session.add(staff)
    await session.commit()
    return RedirectResponse(f"/admin/staff?msg={quote('Мастер создан')}", status_code=303)


@router.get("/{staff_id}")
async def staff_edit_page(
    request: Request,
    staff_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    business = await get_business(session)
    result = await session.execute(
        select(Staff).where(Staff.id == staff_id).options(selectinload(Staff.services))
    )
    staff = result.scalar_one_or_none()
    if staff is None:
        return RedirectResponse(f"/admin/staff?error={quote('Мастер не найден')}", status_code=303)
    return templates.TemplateResponse(
        request,
        "staff/form.html",
        {
            "business": business,
            "staff": staff,
            "services": await _services_for_business(session, business.id),
            "selected_service_ids": {service.id for service in staff.services},
            "active_page": "staff",
            "error": None,
        },
    )


@router.post("/{staff_id}")
async def staff_update(
    request: Request,
    staff_id: uuid.UUID,
    name: str = Form(...),
    description: str = Form(""),
    photo_url: str = Form(""),
    service_ids: list[uuid.UUID] = Form(default=[]),
    sort_order: int = Form(0),
    is_active: str | None = Form(None),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    business = await get_business(session)
    result = await session.execute(
        select(Staff).where(Staff.id == staff_id).options(selectinload(Staff.services))
    )
    staff = result.scalar_one_or_none()
    if staff is None:
        return RedirectResponse(f"/admin/staff?error={quote('Мастер не найден')}", status_code=303)
    staff.name = name.strip()
    staff.description = description.strip() or None
    staff.photo_url = photo_url.strip() or None
    staff.sort_order = sort_order
    staff.is_active = is_active == "on"
    staff.services = await _selected_services(session, business.id, service_ids)
    await session.commit()
    return RedirectResponse(f"/admin/staff?msg={quote('Мастер сохранён')}", status_code=303)


@router.post("/{staff_id}/toggle")
async def staff_toggle(
    request: Request,
    staff_id: uuid.UUID,
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    staff = await session.get(Staff, staff_id)
    if staff is not None:
        staff.is_active = not staff.is_active
        await session.commit()
    return RedirectResponse(f"/admin/staff?msg={quote('Статус мастера изменён')}", status_code=303)
