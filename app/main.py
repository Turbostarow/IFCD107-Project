"""Punto de entrada de la aplicacion FastAPI."""

from fastapi import FastAPI, Request
from fastapi.responses import Response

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

    @app.middleware("http")
    async def security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    return app


app = create_app()
