"""Configuracion de motor SQLAlchemy y fabrica de sesiones."""

from functools import lru_cache
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Crea y cachea el motor SQLAlchemy usando la URL configurada."""
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": int(settings.health_timeout_seconds)},
    )


def get_session_factory() -> sessionmaker[Session]:
    """Devuelve la fabrica de sesiones para acceso a PostgreSQL."""
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
