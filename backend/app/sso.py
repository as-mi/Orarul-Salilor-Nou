"""SSO ASMI (Keycloak, OpenID Connect, Authorization Code + PKCE S256).

Flux BFF (Backend-for-Frontend): FastAPI ține secretul clientului, tokenurile rămân pe
server, iar în browser ajunge doar un cookie de sesiune semnat. Adaptat după
`Orarul-Salilor/src/orar/web/sso.py` — singura parte preluată din proiectul vechi.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from authlib.integrations.starlette_client import OAuth

from .config import Config

#: Ce cerem la autentificare. `orar-profile` aduce câmpurile de studii (pentru grupa propusă).
SCOPE = "openid email profile roles orar-profile"

_furnizor: Furnizor | None = None


class Furnizor:
    """Vorbeste cu Keycloak prin Authlib: redirect, schimbul codului si URL-ul de logout."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._oauth = OAuth()
        self._oauth.register(
            name="asmi",
            client_id=cfg.client_id,
            client_secret=cfg.client_secret,
            server_metadata_url=f"{cfg.issuer}/.well-known/openid-configuration",
            client_kwargs={"scope": SCOPE, "code_challenge_method": "S256"},
        )

    @property
    def client(self):  # noqa: ANN201
        return self._oauth.asmi

    async def authorize_redirect(self, request):  # noqa: ANN001
        return await self.client.authorize_redirect(request, self.cfg.callback_url)

    async def exchange(self, request) -> dict[str, Any]:  # noqa: ANN001
        from authlib.integrations.base_client import OAuthError

        try:
            return await self.client.authorize_access_token(request)
        except OAuthError as exc:
            raise ValueError(exc.error or "autentificare refuzată") from exc

    def logout_url(self, id_token: str | None, post_logout_redirect_uri: str) -> str:
        end = (self.client.server_metadata or {}).get("end_session_endpoint")
        if not end:
            return self.cfg.frontend_url + "/"
        params: dict[str, str] = {
            "post_logout_redirect_uri": post_logout_redirect_uri,
            "client_id": self.cfg.client_id,
        }
        if id_token:
            params["id_token_hint"] = id_token
        return f"{end}?{urlencode(params)}"


def furnizor(cfg: Config) -> Furnizor | None:
    """Furnizorul SSO, sau None dacă SSO-ul nu e configurat."""
    global _furnizor
    if not cfg.sso_enabled:
        return None
    if _furnizor is None or _furnizor.cfg != cfg:
        _furnizor = Furnizor(cfg)
    return _furnizor


def userinfo_din_token(token: dict[str, Any], cfg: Config) -> dict[str, Any]:
    """Identitatea din ID token-ul verificat de Authlib (cheia `userinfo`)."""
    claims = token.get("userinfo") or {}
    sub = str(claims.get("sub") or "")
    email = (claims.get("email") or "").strip().lower() or None
    nume = (
        claims.get("name")
        or " ".join(x for x in (claims.get("given_name"), claims.get("family_name")) if x)
        or claims.get("preferred_username")
        or email
        or "Cont ASMI"
    )[:120]
    realm = sorted(set((claims.get("realm_access") or {}).get("roles") or []))
    client = sorted(
        set(
            ((claims.get("resource_access") or {}).get(cfg.client_id) or {}).get("roles")
            or []
        )
    )
    return {
        "sub": sub,
        "nume": nume,
        "email": email,
        "roluri_realm": realm,
        "roluri_client": client,
        "e_admin": cfg.rol_admin in realm,
    }
