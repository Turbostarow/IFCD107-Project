"""Rutas web renderizadas en servidor con Jinja2."""

from pathlib import Path

import base64
import hashlib
import hmac
import time
import secrets
import httpx
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import get_settings
from app.core.auth import get_current_user
from app.routes.health import get_health_service
from app.services.health_service import HealthService

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(tags=["web"])
_pkce_verifiers: dict[str, str] = {}

@router.get("/auth/login")
def keycloak_login() -> RedirectResponse:
    settings = get_settings()
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    _pkce_verifiers[state] = verifier
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    response = RedirectResponse("/realms/ifcd107/protocol/openid-connect/auth?" + urlencode({"client_id": settings.oidc_client_id, "response_type": "code", "scope": "openid", "state": state, "redirect_uri": "https://localhost/auth/callback", "code_challenge": challenge, "code_challenge_method": "S256"}))
    response.set_cookie("oidc_state", state, httponly=True, samesite="lax", max_age=300)
    return response

@router.get("/auth/callback")
def keycloak_callback(code: str, state: str, request: Request) -> RedirectResponse:
    settings = get_settings()
    if state != request.cookies.get("oidc_state") or state not in _pkce_verifiers:
        raise HTTPException(status_code=400, detail="Estado OIDC invalido.")
    verifier = _pkce_verifiers.pop(state)
    discovery = httpx.get(f"{settings.oidc_issuer_url}/.well-known/openid-configuration", timeout=5).json()
    token = httpx.post(discovery["token_endpoint"], data={"grant_type": "authorization_code", "client_id": settings.oidc_client_id, "code": code, "redirect_uri": "https://localhost/auth/callback", "code_verifier": verifier}, timeout=5)
    if token.status_code >= 400:
        raise HTTPException(status_code=401, detail="No se pudo intercambiar el codigo OIDC.")
    response = RedirectResponse("/", status_code=303)
    response.set_cookie("oidc_access_token", token.json()["access_token"], httponly=True, secure=True, samesite="lax", max_age=3600)
    response.delete_cookie("oidc_state")
    return response

@router.post("/login")
def login(username: str = Form(...), password: str = Form(...)) -> RedirectResponse:
    settings = get_settings()
    if settings.app_env not in {"development", "test"}:
        raise HTTPException(status_code=404, detail="Not found")
    supplied = hashlib.sha256(password.encode()).hexdigest()
    users = {
        settings.dev_lector_username: settings.dev_lector_password_hash,
        settings.dev_analista_username: settings.dev_analista_password_hash,
        settings.dev_administrador_username: settings.dev_administrador_password_hash,
    }
    expected = users.get(username, "")
    if not expected or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales invalidas")
    encoded = base64.urlsafe_b64encode(username.encode()).decode().rstrip("=")
    expires = str(int(time.time()) + 8 * 60 * 60)
    payload = f"{encoded}.{expires}"
    signature = hmac.new(settings.session_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie("dev_session", f"{payload}.{signature}", httponly=True, samesite="lax", max_age=8 * 60 * 60)
    return response

@router.post("/logout")
def logout() -> RedirectResponse:
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie("dev_session")
    return response


@router.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    health_service: HealthService = Depends(get_health_service),
) -> HTMLResponse:
    """Pagina principal con puerta de entrada de login y estado del entorno."""
    settings = get_settings()
    user = None
    if request.cookies.get("dev_session"):
        try:
            user = get_current_user(session=request.cookies.get("dev_session"))
        except HTTPException:
            user = None
    readiness = health_service.get_readiness()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_name": settings.app_name,
            "app_env": settings.app_env,
            "readiness": readiness,
            "user": user,
        },
    )
