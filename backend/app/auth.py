"""Rute de autentificare: login, callback, logout și starea utilizatorului (`/api/me`)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .config import Config, load_config
from .sso import furnizor, userinfo_din_token

router = APIRouter()

COOKIE_NAME = "orar_session"
MAX_AGE = 60 * 60 * 24 * 7  # 7 zile (dev); în producție se scurtează.

#: Utilizator demonstrativ, folosit când ORAR_DEV_USER=1 (fără Keycloak).
_FAKE: dict[str, Any] = {
    "sub": "dev-student-demo",
    "nume": "Student Demo",
    "email": "student.demo@asmi.ro",
    "roluri_realm": ["student", "asmi-member"],
    "roluri_client": ["responsabil-tutoriate"],
    "e_admin": False,
    "id_token": None,
}


def _serializer(secret: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret, salt="orar-session")


def _payload(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "sub": user["sub"],
        "nume": user["nume"],
        "email": user["email"],
        "roluri_realm": user["roluri_realm"],
        "roluri_client": user["roluri_client"],
        "e_admin": user["e_admin"],
        "id_token": user.get("id_token"),
    }


def _public(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "nume": user["nume"],
        "email": user["email"],
        "roluri": {"realm": user["roluri_realm"], "client": user["roluri_client"]},
        "e_admin": user["e_admin"],
    }


def _set_cookie(resp: Response, secret: str, user: dict[str, Any]) -> None:
    resp.set_cookie(
        COOKIE_NAME,
        _serializer(secret).dumps(_payload(user)),
        max_age=MAX_AGE,
        httponly=True,
        samesite="lax",
        path="/",
    )


def _read_user(request: Request, secret: str) -> dict[str, Any] | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    try:
        data = _serializer(secret).loads(token, max_age=MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    return data if isinstance(data, dict) else None


@router.get("/auth/login")
async def login(request: Request):
    cfg = load_config()
    if cfg.dev_user:
        resp = RedirectResponse(cfg.frontend_url + "/", status_code=302)
        _set_cookie(resp, cfg.secret, _FAKE)
        return resp
    f = furnizor(cfg)
    if f is None:
        return JSONResponse({"error": "SSO neconfigurat"}, status_code=503)
    return await f.authorize_redirect(request)


@router.get("/auth/callback")
async def callback(request: Request):
    cfg = load_config()
    f = furnizor(cfg)
    if f is None:
        return JSONResponse({"error": "SSO neconfigurat"}, status_code=503)
    try:
        token = await f.exchange(request)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=401)
    user = userinfo_din_token(token, cfg)
    user["id_token"] = token.get("id_token")
    resp = RedirectResponse(cfg.frontend_url + "/", status_code=302)
    _set_cookie(resp, cfg.secret, user)
    return resp


@router.get("/auth/logout")
async def logout(request: Request):
    cfg = load_config()
    user = _read_user(request, cfg.secret) or {}
    if cfg.sso_enabled:
        f = furnizor(cfg)
        url = f.logout_url(user.get("id_token"), cfg.backend_url + "/")
        resp: Response = RedirectResponse(url, status_code=302)
    else:
        resp = RedirectResponse(cfg.frontend_url + "/", status_code=302)
    resp.delete_cookie(COOKIE_NAME, path="/")
    return resp


@router.get("/api/me")
async def me(request: Request):
    cfg = load_config()
    user = _read_user(request, cfg.secret)
    if user is None:
        return JSONResponse({"error": "neautentificat"}, status_code=401)
    return _public(user)
