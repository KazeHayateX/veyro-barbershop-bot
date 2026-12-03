from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from datetime import time as dt_time
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.admin.csrf import require_csrf
from app.admin.deps import require_admin
from app.admin.templates import templates
from app.db.models import Appointment
from app.db.session import get_session
from app.domain.enums import AppointmentSource, AppointmentStatus
from app.domain.exceptions import BarberBotError
from app.services.booking import (
    cancel_appointment,
    create_appointment,
    get_appointment,
    get_or_create_client,
    reschedule_appointment,
)
from app.services.catalog import get_business, get_service, get_staff, list_services, list_staff
from app.utils.phone import phone_digits

router = APIRouter(prefix="/admin/bookings", tags=["admin-bookings"], dependencies=[Depends(require_admin)])


def _parse_local_datetime(day_value: str, time_value: str, tz_name: str) -> datetime:
    local_day = date.fromisoformat(day_value)
    local_time = dt_time.fromisoformat(time_value)
    return datetime.combine(local_day, local_time, tzinfo=ZoneInfo(tz_name)).astimezone(UTC)


@router.get("")
async def bookings_list(
    request: Request,
    day: str | None = Query(default=None, alias="date"),
    status_filter: str | None = Query(default=None, alias="status"),
    staff_id: uuid.UUID | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
):
    business = await get_business(session)
    tz = ZoneInfo(business.timezone)
    selected_day = date.fromisoformat(day) if day else datetime.now(UTC).astimezone(tz).date()
    day_start = datetime.combine(selected_day, dt_time.min, tzinfo=tz).astimezone(UTC)
    day_end = day_start + timedelta(days=1)

    query = (
        select(Appointment)
        .where(Appointment.start_at >= day_start, Appointment.start_at < day_end)
        .options(
            joinedload(Appointment.client),
            joinedload(Appointment.service),
            joinedload(Appointment.staff),
        )
        .order_by(Appointment.start_at)
    )
    if status_filter:
        query = query.where(Appointment.status == status_filter)
    if staff_id:
        query = query.where(Appointment.staff_id == staff_id)

    result = await session.execute(query)
    appointments = list(result.scalars().unique())
    staff_members = await list_staff(session, business.id, active_only=False)

    return templates.TemplateResponse(
        request,
        "bookings/list.html",
        {
            "business": business,
            "appointments": appointments,
            "selected_day": selected_day,
            "status_filter": status_filter or "",
            "staff_id": staff_id,
            "staff_members": staff_members,
            "statuses": list(AppointmentStatus),
            "active_page": "bookings",
            "message": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


@router.get("/new")
async def booking_new_page(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    business = await get_business(session)
    services = await list_services(session, business.id, active_only=True)
    staff_members = await list_staff(session, business.id, active_only=True)
    tz = ZoneInfo(business.timezone)
    return templates.TemplateResponse(
        request,
        "bookings/form.html",
        {
            "business": business,
            "services": services,
            "staff_members": staff_members,
            "form": {
                "date": datetime.now(UTC).astimezone(tz).date().isoformat(),
                "time": "10:00",
                "client_name": "",
                "phone": "",
                "comment": "",
            },
            "error": None,
            "active_page": "bookings",
        },
    )


@router.post("/new")
async def booking_create(
    request: Request,
    service_id: uuid.UUID = Form(...),
    staff_id: uuid.UUID = Form(...),
    date_value: str = Form(..., alias="date"),
    time_value: str = Form(..., alias="time"),
    client_name: str = Form(...),
    phone: str = Form(...),
    comment: str = Form(""),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    business = await get_business(session)
    services = await list_services(session, business.id, active_only=True)
    staff_members = await list_staff(session, business.id, active_only=True)
    form = {
        "date": date_value,
        "time": time_value,
        "client_name": client_name,
        "phone": phone,
        "comment": comment,
    }
    try:
        service = await get_service(session, service_id)
        staff = await get_staff(session, staff_id)
        start_at = _parse_local_datetime(date_value, time_value, business.timezone)
        if len(phone_digits(phone)) < 10:
            raise ValueError("Укажите телефон минимум из 10 цифр.")
        client = await get_or_create_client(
            session,
            first_name=client_name.strip(),
            phone=phone.strip(),
        )
        appointment = await create_appointment(
            session,
            business=business,
            service=service,
            staff=staff,
            client=client,
            start_at=start_at,
            source=AppointmentSource.ADMIN,
            comment=comment.strip() or None,
        )
    except (BarberBotError, ValueError) as exc:
        return templates.TemplateResponse(
            request,
            "bookings/form.html",
            {
                "business": business,
                "services": services,
                "staff_members": staff_members,
                "form": form,
                "error": str(exc),
                "active_page": "bookings",
            },
            status_code=400,
        )

    return RedirectResponse(
        f"/admin/bookings/{appointment.id}?msg={quote('Запись создана')}",
        status_code=303,
    )


@router.get("/{appointment_id}")
async def booking_detail(
    request: Request,
    appointment_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    appointment = await get_appointment(session, appointment_id)
    tz = ZoneInfo(appointment.business.timezone)
    return templates.TemplateResponse(
        request,
        "bookings/detail.html",
        {
            "business": appointment.business,
            "appointment": appointment,
            "local_start": appointment.start_at.astimezone(tz),
            "local_end": appointment.end_at.astimezone(tz),
            "statuses": list(AppointmentStatus),
            "active_page": "bookings",
            "message": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


@router.post("/{appointment_id}/cancel")
async def booking_cancel(
    request: Request,
    appointment_id: uuid.UUID,
    reason: str = Form(""),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    appointment = await get_appointment(session, appointment_id)
    try:
        await cancel_appointment(
            session,
            appointment,
            actor="admin",
            reason=reason.strip() or "Отменено администратором",
            enforce_client_policy=False,
        )
    except BarberBotError as exc:
        return RedirectResponse(
            f"/admin/bookings/{appointment_id}?error={quote(str(exc))}",
            status_code=303,
        )
    return RedirectResponse(
        f"/admin/bookings/{appointment_id}?msg={quote('Запись отменена')}",
        status_code=303,
    )


@router.post("/{appointment_id}/reschedule")
async def booking_reschedule(
    request: Request,
    appointment_id: uuid.UUID,
    date_value: str = Form(..., alias="date"),
    time_value: str = Form(..., alias="time"),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    appointment = await get_appointment(session, appointment_id)
    try:
        start_at = _parse_local_datetime(date_value, time_value, appointment.business.timezone)
        await reschedule_appointment(
            session,
            appointment,
            new_start_at=start_at,
            actor="admin",
            enforce_client_policy=False,
        )
    except (BarberBotError, ValueError) as exc:
        return RedirectResponse(
            f"/admin/bookings/{appointment_id}?error={quote(str(exc))}",
            status_code=303,
        )
    return RedirectResponse(
        f"/admin/bookings/{appointment_id}?msg={quote('Запись перенесена')}",
        status_code=303,
    )


@router.post("/{appointment_id}/status")
async def booking_status(
    request: Request,
    appointment_id: uuid.UUID,
    new_status: str = Form(...),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    allowed = {AppointmentStatus.COMPLETED.value, AppointmentStatus.NO_SHOW.value}
    if new_status not in allowed:
        return RedirectResponse(
            f"/admin/bookings/{appointment_id}?error={quote('Недопустимый статус')}",
            status_code=303,
        )
    appointment = await get_appointment(session, appointment_id)
    appointment.status = new_status
    await session.commit()
    return RedirectResponse(
        f"/admin/bookings/{appointment_id}?msg={quote('Статус обновлён')}",
        status_code=303,
    )
