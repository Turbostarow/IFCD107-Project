"""Configuracion tipada mediante variables de entorno (sin secretos en codigo)."""

from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parametros de configuracion cargados desde entorno o archivo .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development")
    app_name: str = Field(default="IFCD107 Regresion Segura")
    web_port: int = Field(default=8085)

    database_url: str = Field(
        default="postgresql+psycopg://ifcd107_user:changeme@db:5432/ifcd107_app"
    )
    redis_url: str = Field(default="redis://redis:6379/0")
    rq_queue_name: str = Field(default="training")

    storage_root: Path = Field(default=Path("/app/storage"))

    max_csv_bytes: int = Field(default=10_485_760)
    max_csv_rows: int = Field(default=50_000)
    max_csv_cols: int = Field(default=100)
    rq_job_timeout_seconds: int = Field(default=120)

    health_timeout_seconds: float = Field(default=2.0)
    dev_username: str = Field(default="analyst")
    dev_password_hash: str = Field(default="")
    dev_lector_username: str = Field(default="lector")
    dev_lector_password_hash: str = Field(default="")
    dev_analista_username: str = Field(default="analista")
    dev_analista_password_hash: str = Field(default="")
    dev_administrador_username: str = Field(default="administrador")
    dev_administrador_password_hash: str = Field(default="")
    session_secret: str = Field(default="change-me-in-development")
    oidc_issuer_url: str = Field(default="http://keycloak:8080/realms/ifcd107")
    oidc_client_id: str = Field(default="ifcd107-web")
    oidc_audience: str = Field(default="ifcd107-api")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Devuelve la instancia cacheada de configuracion."""
    return Settings()
