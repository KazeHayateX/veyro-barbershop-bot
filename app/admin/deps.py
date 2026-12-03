from fastapi import HTTPException, Request, status


async def require_admin(request: Request) -> None:
    if not request.session.get("admin_authenticated"):
        raise HTTPException(
            status_code=status.HTTP_303_SEE_OTHER,
            headers={"Location": "/admin/login"},
        )


def admin_login(request: Request) -> str:
    return str(request.session.get("admin_login", "admin"))
