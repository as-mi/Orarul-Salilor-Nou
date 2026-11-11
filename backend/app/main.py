"""Orarul Sălilor — backend FastAPI."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from .articles import articole
from .auth import router as auth_router
from .config import load_config

app = FastAPI(title="Orarul Sălilor", version="0.1.0")

# Authlib folosește request.session ca să țină state/nonce/PKCE între redirect și callback.
app.add_middleware(
    SessionMiddleware,
    secret_key=load_config().secret,
    session_cookie="orar_oauth",
    same_site="lax",
    https_only=False,
)
app.include_router(auth_router)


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
