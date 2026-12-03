from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.admin.deps import require_admin
from app.admin.templates import templates
from app.db.models import Appointment
from app.db.session import get_session
from app.domain.enums import AppointmentStatus
from app.services.catalog import get_business

router = APIRouter(prefix="/admin", tags=["admin-dashboard"], dependencies=[Depends(require_admin)])


@router.get("")
async def dashboard(request: Request, session: AsyncSession = Depends(get_session)):
    business = await get_business(session)
    tz = ZoneInfo(business.timezone)
    now = datetime.now(UTC)
    today = now.astimezone(tz).date()
    day_start = datetime.combine(today, time.min, tzinfo=tz).astimezone(UTC)
    day_end = day_start + timedelta(days=1)
    week_end = day_start + timedelta(days=7)
    month_start = day_start - timedelta(days=30)

    today_bookings = await session.execute(
        select(Appointment)
        .where(
            Appointment.start_at >= day_start,
            Appointment.start_at < day_end,
            Appointment.status != AppointmentStatus.CANCELLED_BY_CLIENT.value,
            Appointment.status != AppointmentStatus.CANCELLED_BY_ADMIN.value,
        )
        .options(
            joinedload(Appointment.client),
            joinedload(Appointment.service),
            joinedload(Appointment.staff),
        )
        .order_by(Appointment.start_at)
    )
    today_items = list(today_bookings.scalars().unique())

    week_count = await session.scalar(
        select(func.count(Appointment.id)).where(
            Appointment.start_at >= day_start,
            Appointment.start_at < week_end,
            Appointment.status == AppointmentStatus.CONFIRMED.value,
        )
    )
    month_total = await session.scalar(
        select(func.count(Appointment.id)).where(
            Appointment.start_at >= month_start,
            Appointment.start_at < day_end,
        )
    )
    month_no_show = await session.scalar(
        select(func.count(Appointment.id)).where(
            Appointment.start_at >= month_start,
            Appointment.start_at < day_end,
            Appointment.status == AppointmentStatus.NO_SHOW.value,
        )
    )
    revenue_cents = await session.scalar(
        select(func.coalesce(func.sum(Appointment.price_cents), 0)).where(
            Appointment.start_at >= day_start,
            Appointment.start_at < week_end,
            Appointment.status.in_(
                [
                    AppointmentStatus.CONFIRMED.value,
                    AppointmentStatus.COMPLETED.value,
                ]
            ),
        )
    )

    stats = {
        "today_count": len(today_items),
        "week_count": int(week_count or 0),
        "revenue_cents": int(revenue_cents or 0),
        "no_show_rate": round((month_no_show or 0) / month_total * 100, 1)
        if month_total
        else 0,
    }
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "business": business,
            "today": today,
            "stats": stats,
            "today_items": today_items,
            "active_page": "dashboard",
        },
    )
