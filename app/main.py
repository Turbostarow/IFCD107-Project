"""Punto de entrada de la aplicacion FastAPI."""

from fastapi import FastAPI

from app.core.config import get_settings
from app.routes.datasets import router as datasets_router
from app.routes.health import router as health_router
from app.routes.web import router as web_router


def create_app() -> FastAPI:
    """Construye la instancia FastAPI con rutas web y de salud."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.3.0",
        docs_url="/docs",
        redoc_url=None,
    )
    app.include_router(health_router)
    app.include_router(datasets_router)
    app.include_router(web_router)
    return app


app = create_app()
