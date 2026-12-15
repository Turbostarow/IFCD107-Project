"""Dependencia temprana de identidad (sustituida por Keycloak/JWT en Sesiones 12-13)."""

from dataclasses import dataclass

import base64
import hashlib
import hmac
import time
from fastapi import Cookie, Depends, Header, HTTPException, status

from app.core.config import get_settings


@dataclass(frozen=True)
class CurrentUser:
    """Identidad autenticada propagada a servicios y repositorios."""

    sub: str
    roles: tuple[str, ...]

    def has_role(self, role: str) -> bool:
        return role in self.roles


def get_current_user(
    session: str | None = Cookie(default=None, alias="dev_session"),
    x_dev_user: str | None = Header(default=None, alias="X-Dev-User"),
    x_dev_roles: str | None = Header(default=None, alias="X-Dev-Roles"),
) -> CurrentUser:
    """Devuelve el usuario simulado unicamente en entorno local/test."""
    settings = get_settings()
    if settings.app_env not in {"development", "test"}:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticacion OIDC/JWT requerida.",
        )
    settings = get_settings()
    if session:
        try:
            encoded_user, expires, signature = session.split(".", 2)
            payload = f"{encoded_user}.{expires}"
            expected = hmac.new(settings.session_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
            if hmac.compare_digest(signature, expected) and int(expires) > int(time.time()):
                sub = base64.urlsafe_b64decode(encoded_user + "===").decode()
                return CurrentUser(sub=sub, roles=("analista",))
        except (ValueError, TypeError, UnicodeDecodeError):
            pass
    sub = (x_dev_user or "dev-analista-1").strip()
    roles_raw = x_dev_roles or "analista"
    roles = tuple(r.strip() for r in roles_raw.split(",") if r.strip())
    return CurrentUser(sub=sub, roles=roles)


def require_analista(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Exige rol analista para importar datasets."""
    if not user.has_role("analista"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere rol 'analista' para importar datasets.",
        )
    return user
