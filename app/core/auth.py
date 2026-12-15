"""Dependencia temprana de identidad (sustituida por Keycloak/JWT en Sesiones 12-13)."""

from dataclasses import dataclass

import base64
import hashlib
import hmac
import time
import jwt
import httpx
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
    authorization: str | None = Header(default=None),
    oidc_access_token: str | None = Cookie(default=None),
) -> CurrentUser:
    """Devuelve el usuario simulado unicamente en entorno local/test."""
    settings = get_settings()
    if settings.app_env not in {"development", "test"}:
        authorization = authorization or (f"Bearer {oidc_access_token}" if oidc_access_token else None)
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Token Bearer requerido.")
        token = authorization.removeprefix("Bearer ").strip()
        try:
            config = httpx.get(f"{settings.oidc_issuer_url}/.well-known/openid-configuration", timeout=3).json()
            keys = httpx.get(config["jwks_uri"], timeout=3).json()
            header = jwt.get_unverified_header(token)
            jwk = next(key for key in keys["keys"] if key["kid"] == header["kid"])
            claims = jwt.decode(token, jwt.algorithms.RSAAlgorithm.from_jwk(jwk), algorithms=["RS256"], audience=settings.oidc_audience, issuer=settings.oidc_issuer_url)
            roles = tuple(claims.get("realm_access", {}).get("roles", []))
            return CurrentUser(sub=claims["sub"], roles=roles)
        except Exception as exc:
            raise HTTPException(status_code=401, detail="Token OIDC invalido.") from exc
    settings = get_settings()
    if session:
        try:
            encoded_user, expires, signature = session.split(".", 2)
            payload = f"{encoded_user}.{expires}"
            expected = hmac.new(settings.session_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
            if hmac.compare_digest(signature, expected) and int(expires) > int(time.time()):
                sub = base64.urlsafe_b64decode(encoded_user + "===").decode()
                roles_by_username = {
                    settings.dev_lector_username: ("lector",),
                    settings.dev_analista_username: ("analista",),
                    settings.dev_administrador_username: ("administrador",),
                }
                return CurrentUser(sub=sub, roles=roles_by_username.get(sub, ("analista",)))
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
