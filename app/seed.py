import asyncio
from datetime import time

from sqlalchemy import select

from app.admin.security import hash_password
from app.config import get_settings
from app.db.models import AdminUser, Break, Business, Service, Staff, WorkingHours
from app.db.session import SessionLocal
from app.logging import setup_logging

SERVICES = [
    ("Мужская стрижка", "Классическая стрижка с укладкой", 60, 2500, 1),
    ("Стрижка бороды", "Моделирование и уход за бородой", 30, 1500, 2),
    ("Стрижка + борода", "Комплексный уход", 90, 3500, 3),
]

STAFF = [
    ("Алексей", "Барбер с опытом 6 лет. Классика и фейды."),
    ("Дмитрий", "Барбер с опытом 4 года. Текстурные стрижки."),
]


async def main() -> None:
    setup_logging()
    settings = get_settings()
    async with SessionLocal() as session:
        existing = await session.execute(select(Business).limit(1))
        if existing.scalar_one_or_none() is not None:
            print("Seed skipped: business already exists")
            return

        business = Business(
            name="VEYRO",
            address="ул. Примерная, 10",
            phone="+7 999 000-00-00",
            timezone=settings.business_timezone,
            currency="RUB",
            admin_telegram_id=settings.admin_telegram_id,
        )
        session.add(business)
        await session.flush()

        session.add(
            AdminUser(
                business_id=business.id,
                login=settings.admin_login,
                password_hash=settings.admin_password_hash or hash_password("admin"),
                role="owner",
            )
        )

        services: list[Service] = []
        for name, description, duration, price, order in SERVICES:
            service = Service(
                business_id=business.id,
                name=name,
                description=description,
                duration_min=duration,
                price_cents=price * 100,
                currency="RUB",
                sort_order=order,
            )
            session.add(service)
            services.append(service)

        staff_members: list[Staff] = []
        for index, (name, description) in enumerate(STAFF, start=1):
            staff = Staff(
                business_id=business.id,
                name=name,
                description=description,
                sort_order=index,
            )
            staff.services = services
            session.add(staff)
            staff_members.append(staff)

        await session.flush()

        for staff in staff_members:
            for weekday in range(6):
                session.add(
                    WorkingHours(
                        staff_id=staff.id,
                        weekday=weekday,
                        start_time=time(10, 0),
                        end_time=time(20, 0),
                    )
                )
                session.add(
                    Break(
                        staff_id=staff.id,
                        weekday=weekday,
                        start_time=time(14, 0),
                        end_time=time(15, 0),
                        title="Обед",
                    )
                )

        await session.commit()
        print("Seed completed")
        print(f"Business: {business.name}")
        print(f"Admin login: {settings.admin_login}")


if __name__ == "__main__":
    asyncio.run(main())
