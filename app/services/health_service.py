"""Servicio de salud (liveness y readiness) sin exposicion de secretos."""

from dataclasses import dataclass

from app.repositories.health_repository import HealthRepository


@dataclass(frozen=True)
class ReadinessReport:
    """Resultado estructurado de disponibilidad de dependencias."""

    is_ready: bool
    database_status: str
    redis_status: str

    def to_dict(self) -> dict:
        """Serializa el informe con campos seguros para clientes externos."""
        return {
            "status": "ready" if self.is_ready else "not_ready",
            "checks": {
                "database": self.database_status,
                "redis": self.redis_status,
            },
        }


class HealthService:
    """Coordina las comprobaciones de vida y disponibilidad."""

    def __init__(self, repository: HealthRepository | None = None) -> None:
        self._repository = repository or HealthRepository()

    def get_liveness(self) -> dict[str, str]:
        """Confirma que el proceso FastAPI esta vivo."""
        return {"status": "alive", "service": "ifcd107-web"}

    def get_readiness(self) -> ReadinessReport:
        """Comprueba PostgreSQL y Redis sin filtrar detalles internos."""
        db_ok = self._repository.check_database()
        redis_ok = self._repository.check_redis()
        return ReadinessReport(
            is_ready=db_ok and redis_ok,
            database_status="ok" if db_ok else "unavailable",
            redis_status="ok" if redis_ok else "unavailable",
        )
