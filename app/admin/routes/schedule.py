from __future__ import annotations

import uuid
from datetime import UTC, datetime
from datetime import time as dt_time
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.csrf import require_csrf
from app.admin.deps import require_admin
from app.admin.templates import templates
from app.db.models import Break, TimeOff, WorkingHours
from app.db.session import get_session
from app.services.catalog import get_business, list_staff

router = APIRouter(prefix="/admin/schedule", tags=["admin-schedule"], dependencies=[Depends(require_admin)])


@router.get("")
async def schedule_page(
    request: Request,
    staff_id: uuid.UUID | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
):
    business = await get_business(session)
    staff_members = await list_staff(session, business.id, active_only=False)
    selected = next((item for item in staff_members if item.id == staff_id), None)
    if selected is None and staff_members:
        selected = staff_members[0]

    working_hours: list[WorkingHours] = []
    breaks: list[Break] = []
    time_offs: list[TimeOff] = []
    if selected is not None:
        working_hours = list(
            (
                await session.execute(
                    select(WorkingHours)
                    .where(WorkingHours.staff_id == selected.id)
                    .order_by(WorkingHours.weekday, WorkingHours.start_time)
                )
            ).scalars()
        )
        breaks = list(
            (
                await session.execute(
                    select(Break)
                    .where(Break.staff_id == selected.id)
                    .order_by(Break.weekday, Break.start_time)
                )
            ).scalars()
        )
        time_offs = list(
            (
                await session.execute(
                    select(TimeOff)
                    .where(TimeOff.staff_id == selected.id)
                    .order_by(TimeOff.start_at)
                )
            ).scalars()
        )

    return templates.TemplateResponse(
        request,
        "schedule/index.html",
        {
            "business": business,
            "staff_members": staff_members,
            "selected_staff": selected,
            "working_hours": working_hours,
            "breaks": breaks,
            "time_offs": time_offs,
            "weekdays": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"],
            "active_page": "schedule",
            "message": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


def _redirect(staff_id: uuid.UUID, message: str) -> RedirectResponse:
    return RedirectResponse(
        f"/admin/schedule?staff_id={staff_id}&msg={quote(message)}",
        status_code=303,
    )


@router.post("/working-hours")
async def add_working_hours(
    request: Request,
    staff_id: uuid.UUID = Form(...),
    weekday: int = Form(...),
    start_time: str = Form(...),
    end_time: str = Form(...),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    try:
        start = dt_time.fromisoformat(start_time)
        end = dt_time.fromisoformat(end_time)
        if end <= start:
            raise ValueError
        session.add(
            WorkingHours(
                staff_id=staff_id,
                weekday=weekday,
                start_time=start,
                end_time=end,
            )
        )
        await session.commit()
    except ValueError:
        return RedirectResponse(
            f"/admin/schedule?staff_id={staff_id}&error={quote('Некорректный интервал')}",
            status_code=303,
        )
    return _redirect(staff_id, "Рабочие часы добавлены")


@router.post("/breaks")
async def add_break(
    request: Request,
    staff_id: uuid.UUID = Form(...),
    weekday: int = Form(...),
    start_time: str = Form(...),
    end_time: str = Form(...),
    title: str = Form("Перерыв"),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    try:
        start = dt_time.fromisoformat(start_time)
        end = dt_time.fromisoformat(end_time)
        if end <= start:
            raise ValueError
        session.add(
            Break(
                staff_id=staff_id,
                weekday=weekday,
                start_time=start,
                end_time=end,
                title=title.strip() or "Перерыв",
            )
        )
        await session.commit()
    except ValueError:
        return RedirectResponse(
            f"/admin/schedule?staff_id={staff_id}&error={quote('Некорректный перерыв')}",
            status_code=303,
        )
    return _redirect(staff_id, "Перерыв добавлен")


@router.post("/time-off")
async def add_time_off(
    request: Request,
    staff_id: uuid.UUID = Form(...),
    start_at: str = Form(...),
    end_at: str = Form(...),
    reason: str = Form(""),
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    business = await get_business(session)
    tz = ZoneInfo(business.timezone)
    try:
        start = datetime.fromisoformat(start_at)
        end = datetime.fromisoformat(end_at)
        if start.tzinfo is None:
            start = start.replace(tzinfo=tz)
        if end.tzinfo is None:
            end = end.replace(tzinfo=tz)
        if end <= start:
            raise ValueError
        session.add(
            TimeOff(
                staff_id=staff_id,
                start_at=start.astimezone(UTC),
                end_at=end.astimezone(UTC),
                reason=reason.strip() or None,
            )
        )
        await session.commit()
    except ValueError:
        return RedirectResponse(
            f"/admin/schedule?staff_id={staff_id}&error={quote('Некорректный период')}",
            status_code=303,
        )
    return _redirect(staff_id, "Выходной добавлен")


@router.post("/working-hours/{item_id}/delete")
async def delete_working_hours(
    request: Request,
    item_id: uuid.UUID,
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    item = await session.get(WorkingHours, item_id)
    if item is not None:
        staff_id = item.staff_id
        await session.delete(item)
        await session.commit()
        return _redirect(staff_id, "Рабочие часы удалены")
    return RedirectResponse("/admin/schedule", status_code=303)


@router.post("/breaks/{item_id}/delete")
async def delete_break(
    request: Request,
    item_id: uuid.UUID,
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    item = await session.get(Break, item_id)
    if item is not None:
        staff_id = item.staff_id
        await session.delete(item)
        await session.commit()
        return _redirect(staff_id, "Перерыв удалён")
    return RedirectResponse("/admin/schedule", status_code=303)


@router.post("/time-off/{item_id}/delete")
async def delete_time_off(
    request: Request,
    item_id: uuid.UUID,
    csrf_token: str = Form(...),
    session: AsyncSession = Depends(get_session),
):
    require_csrf(request, csrf_token)
    item = await session.get(TimeOff, item_id)
    if item is not None:
        staff_id = item.staff_id
        await session.delete(item)
        await session.commit()
        return _redirect(staff_id, "Выходной удалён")
    return RedirectResponse("/admin/schedule", status_code=303)
