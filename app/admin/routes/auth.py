from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.admin.csrf import require_csrf
from app.admin.security import verify_password
from app.admin.templates import templates
from app.config import get_settings

router = APIRouter(prefix="/admin", tags=["admin-auth"])
settings = get_settings()


@router.get("/login")
async def login_page(request: Request):
    if request.session.get("admin_authenticated"):
        return RedirectResponse("/admin", status_code=303)
    return templates.TemplateResponse(request, "login.html", {"error": None})


@router.post("/login")
async def login(
    request: Request,
    login: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(...),
):
    require_csrf(request, csrf_token)

    valid = login == settings.admin_login and verify_password(
        password, settings.admin_password_hash
    )
    if (
        not valid
        and settings.environment == "dev"
        and not settings.admin_password_hash
        and login == settings.admin_login
        and password == "admin"
    ):
        valid = True

    if not valid:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": "Неверный логин или пароль"},
            status_code=401,
        )

    request.session.clear()
    request.session["admin_authenticated"] = True
    request.session["admin_login"] = login
    return RedirectResponse("/admin", status_code=303)


@router.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/admin/login", status_code=303)
