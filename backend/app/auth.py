"""Rute de autentificare: login, callback, logout și starea utilizatorului (`/api/me`).

La intrare se creează (sau se leagă) contul din USER, cu rolurile SSO de atunci; `/api/me` spune
și drepturile contului, ca frontendul să arate doar secțiunile permise."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from .config import Config, load_config
from .conturi import asigura_cont, profesorul_contului
from .voluntari import isi_alege_departamentul, traininguri
from .db.engine import get_db
from .permisiuni import drepturi
from .sso import EroareSso, furnizor, userinfo_din_token

router = APIRouter()

COOKIE_NAME = "orar_session"
MAX_AGE = 60 * 60 * 24 * 7  # 7 zile (dev); în producție se scurtează.

#: Utilizator demonstrativ, folosit când ORAR_DEV_USER=1 (fără Keycloak).
_FAKE: dict[str, Any] = {
    "sub": "dev-student-demo",
    "nume": "Student Demo",
    "email": "student.demo@asmi.ro",
    "email_verificat": True,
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
        "email_verificat": bool(user.get("email_verificat")),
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
        secure=load_config().https,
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


def utilizator_curent(request: Request) -> dict[str, Any] | None:
    """Utilizatorul din cookie-ul de sesiune, sau None. Folosit de rutele de admin."""
    return _read_user(request, load_config().secret)


@router.get("/auth/login")
async def login(request: Request, db: Session = Depends(get_db)):
    cfg = load_config()
    if cfg.dev_user:
        user = {**_FAKE, "e_admin": cfg.dev_admin}
        asigura_cont(db, user)
        resp = RedirectResponse(cfg.frontend_url + "/", status_code=302)
        _set_cookie(resp, cfg.secret, user)
        return resp
    f = furnizor(cfg)
    if f is None:
        return JSONResponse({"error": "SSO neconfigurat"}, status_code=503)
    return await f.authorize_redirect(request)


@router.get("/auth/callback")
async def callback(request: Request, db: Session = Depends(get_db)):
    cfg = load_config()
    f = furnizor(cfg)
    if f is None:
        return JSONResponse({"error": "SSO neconfigurat"}, status_code=503)
    try:
        token = await f.exchange(request)
        claims_access = f.verifica_access_token(token.get("access_token") or "")
    except EroareSso as exc:
        return JSONResponse({"error": str(exc)}, status_code=401)
    user = userinfo_din_token(token, cfg, claims_access)
    user["id_token"] = token.get("id_token")
    asigura_cont(db, user)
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
def me(request: Request, db: Session = Depends(get_db)):
    cfg = load_config()
    user = _read_user(request, cfg.secret)
    if user is None:
        return JSONResponse({"error": "neautentificat"}, status_code=401)
    cont = asigura_cont(db, user)
    d = drepturi(db, user)
    prof = profesorul_contului(db, cont.id)
    return {
        **_public(user),
        "rol": cont.rol,
        "profesor": {"id": prof.id_profesor, "nume": prof.nume} if prof else None,
        "permisiuni": sorted(d.permisiuni),
        "are_panou": d.are_panou,
        # voluntarii: departamentul lor și trainingurile făcute la alte departamente (id-uri)
        "departament": cont.id_departament,
        "traininguri": traininguri(db, cont.id),
        "alege_departament": isi_alege_departamentul(user, cont),
    }
