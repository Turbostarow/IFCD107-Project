"""Comprobaciones de conectividad con PostgreSQL y Redis para readiness."""

from redis import Redis
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import get_engine


class HealthRepository:
    """Ejecuta sondas ligeras contra las dependencias de almacenamiento y cola."""

    def check_database(self) -> bool:
        """Verifica que PostgreSQL responde a una consulta trivial."""
        try:
            engine = get_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def check_redis(self) -> bool:
        """Verifica que Redis responde a PING dentro del timeout configurado."""
        settings = get_settings()
        try:
            client = Redis.from_url(
                settings.redis_url,
                socket_connect_timeout=settings.health_timeout_seconds,
                socket_timeout=settings.health_timeout_seconds,
            )
            try:
                return bool(client.ping())
            finally:
                client.close()
        except Exception:
            return False
