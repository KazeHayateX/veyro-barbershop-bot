from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.csrf import require_csrf
from app.admin.deps import require_admin
from app.admin.templates import templates
from app.db.session import get_session
from app.services.catalog import get_business

router = APIRouter(prefix="/admin/settings", tags=["admin-settings"], dependencies=[Depends(require_admin)])


@router.get("")
async def settings_page(request: Request, session: AsyncSession = Depends(get_session)):
    business = await get_business(session)
    return templates.TemplateResponse(
        request,
        "settings/index.html",
        {
            "business": business,
            "active_page": "settings",
            "message": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


@router.post("")
async def settings_update(
    request: Request,
    name: str = Form(...),
    address: str = Form(""),
    phone: str = Form(""),
    timezone: str = Form("Europe/Moscow"),
    currency: str = Form("RUB"),
    admin_telegram_id: str = Form(""),
    slot_step_min: int = Form(30),
    buffer_min: int = Form(15),
    booking_horizon_days: int = Form(60),
    lead_time_min: int = Form(120),
    cancellation_hours: int = Form(2),
    max_active_bookings: int = Form(3),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    business = await get_business(session)
    try:
        telegram_id = int(admin_telegram_id) if admin_telegram_id.strip() else None
    except ValueError:
        return RedirectResponse(
            f"/admin/settings?error={quote('Telegram ID должен быть числом')}",
            status_code=303,
        )

    business.name = name.strip()
    business.address = address.strip() or None
    business.phone = phone.strip() or None
    business.timezone = timezone.strip() or "Europe/Moscow"
    business.currency = currency.strip().upper() or "RUB"
    business.admin_telegram_id = telegram_id
    business.slot_step_min = max(5, slot_step_min)
    business.buffer_min = max(0, buffer_min)
    business.booking_horizon_days = max(1, booking_horizon_days)
    business.lead_time_min = max(0, lead_time_min)
    business.cancellation_hours = max(0, cancellation_hours)
    business.max_active_bookings = max(1, max_active_bookings)
    await session.commit()
    return RedirectResponse(f"/admin/settings?msg={quote('Настройки сохранены')}", status_code=303)
