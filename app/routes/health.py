"""Endpoints de liveness y readiness para Docker y observabilidad."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from app.services.health_service import HealthService

router = APIRouter(prefix="/health", tags=["health"])


def get_health_service() -> HealthService:
    """Proveedor de dependencia para HealthService."""
    return HealthService()


@router.get("/live")
def health_live(service: HealthService = Depends(get_health_service)) -> dict[str, str]:
    """Comprobacion de vida del proceso web."""
    return service.get_liveness()


@router.get("/ready")
def health_ready(service: HealthService = Depends(get_health_service)) -> JSONResponse:
    """Comprobacion de disponibilidad de PostgreSQL y Redis (503 si falla alguno)."""
    report = service.get_readiness()
    http_status = status.HTTP_200_OK if report.is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=http_status, content=report.to_dict())
