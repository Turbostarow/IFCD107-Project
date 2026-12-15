"""Rutas web renderizadas en servidor con Jinja2."""

from pathlib import Path

import base64
import hashlib
import hmac
import time
from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import get_settings
from app.core.auth import get_current_user
from app.routes.health import get_health_service
from app.services.health_service import HealthService

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(tags=["web"])

@router.post("/login")
def login(username: str = Form(...), password: str = Form(...)) -> RedirectResponse:
    settings = get_settings()
    if settings.app_env not in {"development", "test"}:
        raise HTTPException(status_code=404, detail="Not found")
    supplied = hashlib.sha256(password.encode()).hexdigest()
    users = {
        settings.dev_lector_username: settings.dev_lector_password_hash,
        settings.dev_analista_username: settings.dev_analista_password_hash,
        settings.dev_administrador_username: settings.dev_administrador_password_hash,
    }
    expected = users.get(username, "")
    if not expected or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales invalidas")
    encoded = base64.urlsafe_b64encode(username.encode()).decode().rstrip("=")
    expires = str(int(time.time()) + 8 * 60 * 60)
    payload = f"{encoded}.{expires}"
    signature = hmac.new(settings.session_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie("dev_session", f"{payload}.{signature}", httponly=True, samesite="lax", max_age=8 * 60 * 60)
    return response

@router.post("/logout")
def logout() -> RedirectResponse:
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie("dev_session")
    return response


@router.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    health_service: HealthService = Depends(get_health_service),
) -> HTMLResponse:
    """Pagina principal con puerta de entrada de login y estado del entorno."""
    settings = get_settings()
    user = None
    if request.cookies.get("dev_session"):
        try:
            user = get_current_user(session=request.cookies.get("dev_session"))
        except HTTPException:
            user = None
    readiness = health_service.get_readiness()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_name": settings.app_name,
            "app_env": settings.app_env,
            "readiness": readiness,
            "user": user,
        },
    )
