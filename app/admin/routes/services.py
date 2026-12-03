from __future__ import annotations

import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.csrf import require_csrf
from app.admin.deps import require_admin
from app.admin.templates import templates
from app.db.models import Service
from app.db.session import get_session
from app.services.catalog import get_business

router = APIRouter(prefix="/admin/services", tags=["admin-services"], dependencies=[Depends(require_admin)])


@router.get("")
async def services_list(request: Request, session: AsyncSession = Depends(get_session)):
    business = await get_business(session)
    result = await session.execute(
        select(Service)
        .where(Service.business_id == business.id)
        .order_by(Service.sort_order, Service.name)
    )
    return templates.TemplateResponse(
        request,
        "services/list.html",
        {
            "business": business,
            "services": list(result.scalars()),
            "active_page": "services",
            "message": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


@router.post("")
async def service_create(
    request: Request,
    name: str = Form(...),
    description: str = Form(""),
    duration_min: int = Form(...),
    price_rub: float = Form(...),
    sort_order: int = Form(0),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    business = await get_business(session)
    if duration_min <= 0 or price_rub < 0:
        return RedirectResponse(
            f"/admin/services?error={quote('Длительность должна быть больше 0, цена — не отрицательной')}",
            status_code=303,
        )
    session.add(
        Service(
            business_id=business.id,
            name=name.strip(),
            description=description.strip() or None,
            duration_min=duration_min,
            price_cents=round(price_rub * 100),
            currency=business.currency,
            sort_order=sort_order,
        )
    )
    await session.commit()
    return RedirectResponse(f"/admin/services?msg={quote('Услуга создана')}", status_code=303)


@router.get("/{service_id}")
async def service_edit_page(
    request: Request,
    service_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    business = await get_business(session)
    service = await session.get(Service, service_id)
    if service is None:
        return RedirectResponse(f"/admin/services?error={quote('Услуга не найдена')}", status_code=303)
    return templates.TemplateResponse(
        request,
        "services/form.html",
        {
            "business": business,
            "service": service,
            "active_page": "services",
            "error": None,
        },
    )


@router.post("/{service_id}")
async def service_update(
    request: Request,
    service_id: uuid.UUID,
    name: str = Form(...),
    description: str = Form(""),
    duration_min: int = Form(...),
    price_rub: float = Form(...),
    sort_order: int = Form(0),
    is_active: str | None = Form(None),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    service = await session.get(Service, service_id)
    if service is None:
        return RedirectResponse(f"/admin/services?error={quote('Услуга не найдена')}", status_code=303)
    if duration_min <= 0 or price_rub < 0:
        return RedirectResponse(
            f"/admin/services/{service_id}?error={quote('Некорректные данные')}",
            status_code=303,
        )
    service.name = name.strip()
    service.description = description.strip() or None
    service.duration_min = duration_min
    service.price_cents = round(price_rub * 100)
    service.sort_order = sort_order
    service.is_active = is_active == "on"
    await session.commit()
    return RedirectResponse(f"/admin/services?msg={quote('Услуга сохранена')}", status_code=303)


@router.post("/{service_id}/toggle")
async def service_toggle(
    request: Request,
    service_id: uuid.UUID,
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    service = await session.get(Service, service_id)
    if service is not None:
        service.is_active = not service.is_active
        await session.commit()
    return RedirectResponse(f"/admin/services?msg={quote('Статус услуги изменён')}", status_code=303)
