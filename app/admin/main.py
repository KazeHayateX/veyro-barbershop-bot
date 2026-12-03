from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis
from sqlalchemy import text
from starlette.middleware.sessions import SessionMiddleware

from app.admin.routes import auth, bookings, dashboard, schedule, services, settings, staff
from app.admin.templates import BASE_DIR
from app.config import get_settings
from app.db.session import SessionLocal
from app.logging import setup_logging

app_settings = get_settings()
setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="VEYRO Admin", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    SessionMiddleware,
    secret_key=app_settings.secret_key,
    session_cookie="barberbot_admin",
    same_site="lax",
    https_only=app_settings.environment == "prod",
    max_age=60 * 60 * 12,
)

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static",
)

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(bookings.router)
app.include_router(services.router)
app.include_router(staff.router)
app.include_router(schedule.router)
app.include_router(settings.router)


@app.get("/")
async def root():
    return RedirectResponse("/admin", status_code=303)


@app.get("/healthz")
async def healthz():
    checks: dict[str, str] = {}
    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:  # noqa: BLE001
        checks["database"] = f"error: {exc.__class__.__name__}"

    try:
        redis = Redis.from_url(app_settings.redis_url)
        await redis.ping()
        await redis.aclose()
        checks["redis"] = "ok"
    except Exception as exc:  # noqa: BLE001
        checks["redis"] = f"error: {exc.__class__.__name__}"

    status_code = 200 if all(value == "ok" for value in checks.values()) else 503
    return JSONResponse(checks, status_code=status_code)
