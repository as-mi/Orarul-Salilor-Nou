"""Orarul Sălilor: backend FastAPI."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from .admin import router as admin_router
from .articles import articole
from .auth import router as auth_router
from .config import load_config
from .public import router as orar_router
from .public.calendar import router as calendar_router
from .public.eu import router as eu_router
from .public.export import router as export_router
from .public.export_calendar_asmi import router as export_calendar_asmi_router
from .public.orar_meu import router as orar_meu_router
from .public.interfata import router as interfata_router
from .public.sesizari import router as sesizari_router
from .tutoriate.public import router as tutoriate_router

app = FastAPI(title="Orarul Sălilor", version="0.1.0")

# Authlib folosește request.session ca să țină state/nonce/PKCE între redirect și callback.
app.add_middleware(
    SessionMiddleware,
    secret_key=load_config().secret,
    session_cookie="orar_oauth",
    same_site="lax",
    https_only=load_config().https,
)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(orar_router)
app.include_router(eu_router)
app.include_router(export_router)
app.include_router(export_calendar_asmi_router)
app.include_router(orar_meu_router)
app.include_router(calendar_router)
app.include_router(sesizari_router)
app.include_router(interfata_router)
app.include_router(tutoriate_router)


@app.get("/")
async def root():
    # Folosit la finalul logout-ului SSO: Keycloak întoarce browserul pe backend_url/, de unde
    # îl trimitem înapoi pe frontend.
    return RedirectResponse(load_config().frontend_url + "/", status_code=302)


@app.get("/api/articles")
def api_articles():
    return {"articole": articole()}


@app.get("/healthz")
async def healthz():
    return {"ok": True}
