"""Rutas web renderizadas en servidor con Jinja2."""

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.core.config import get_settings
from app.routes.health import get_health_service
from app.services.health_service import HealthService

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(tags=["web"])


@router.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    health_service: HealthService = Depends(get_health_service),
) -> HTMLResponse:
    """Pagina principal con puerta de entrada de login y estado del entorno."""
    settings = get_settings()
    readiness = health_service.get_readiness()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_name": settings.app_name,
            "app_env": settings.app_env,
            "readiness": readiness,
        },
    )
