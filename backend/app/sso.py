"""SSO ASMI (Keycloak, OpenID Connect, Authorization Code + PKCE S256).

Flux BFF (Backend-for-Frontend): FastAPI ține secretul clientului, tokenurile rămân pe
server, iar în browser ajunge doar un cookie de sesiune semnat. Adaptat după
`Orarul-Salilor/src/orar/web/sso.py`, singura parte preluată din proiectul vechi.
"""
from __future__ import annotations

import threading
import time as _time
from typing import Any
from urllib.parse import urlencode

import httpx
from authlib.integrations.starlette_client import OAuth

from .config import Config

#: Ce cerem la autentificare. `orar-profile` aduce câmpurile de studii (pentru grupa propusă).
SCOPE = "openid email profile roles orar-profile"

#: Roluri de realm care fac dintr-un cont un admin al Orarului, pe lângă cel configurat
#: (ORAR_SSO_ROL_ADMIN, implicit "cddd"). `asmi-admin` e adminul general ASMI.
ROLURI_ADMIN_EXTRA = ("asmi-admin",)

_furnizor: Furnizor | None = None


class EroareSso(Exception):
    """Un token sau un răspuns Keycloak pe care nu-l acceptăm."""


class Furnizor:
    """Vorbește cu Keycloak prin Authlib: redirect, schimbul codului, verificarea JWT."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._oauth = OAuth()
        self._oauth.register(
            name="asmi",
            client_id=cfg.client_id,
            client_secret=cfg.client_secret,
            server_metadata_url=f"{cfg.issuer}/.well-known/openid-configuration",
            # 15 s în loc de 5 (implicit httpx): un Keycloak lent nu mai înseamnă eroare la login
            client_kwargs={"scope": SCOPE, "code_challenge_method": "S256", "timeout": 15},
        )
        self._jwks: dict[str, Any] | None = None
        self._jwks_la = 0.0
        self._lacat = threading.Lock()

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
            raise EroareSso(exc.error or "autentificare refuzată") from exc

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

    def jwks(self, *, proaspat: bool = False) -> dict[str, Any]:
        """Cheile de semnătură ale realm-ului, din metadata OIDC (cached)."""
        with self._lacat:
            if self._jwks is None or (proaspat and _time.monotonic() - self._jwks_la > 60):
                jwks_uri = (self.client.server_metadata or {}).get("jwks_uri")
                if not jwks_uri:
                    raise EroareSso("metadata OIDC fără jwks_uri")
                r = httpx.get(jwks_uri, timeout=10)
                r.raise_for_status()
                self._jwks, self._jwks_la = r.json(), _time.monotonic()
            return self._jwks

    def verifica_access_token(self, token: str) -> dict[str, Any]:
        """Claims-urile access token-ului (semnătură, emitent, expirare). Rolurile stau aici."""
        from joserfc import jwt
        from joserfc.errors import JoseError
        from joserfc.jwk import KeySet

        def decodeaza(chei: dict[str, Any]) -> dict[str, Any]:
            return jwt.decode(
                token, KeySet.import_key_set(chei), algorithms=["RS256", "ES256", "PS256"]
            ).claims

        try:
            try:
                claims = decodeaza(self.jwks())
            except (JoseError, ValueError):
                claims = decodeaza(self.jwks(proaspat=True))
            jwt.JWTClaimsRegistry(
                iss={"essential": True, "value": self.cfg.issuer}, exp={"essential": True}
            ).validate(claims)
        except (JoseError, ValueError) as e:
            raise EroareSso(f"token invalid: {e}") from e
        return claims


def furnizor(cfg: Config) -> Furnizor | None:
    """Furnizorul SSO, sau None dacă SSO-ul nu e configurat."""
    global _furnizor
    if not cfg.sso_enabled:
        return None
    if _furnizor is None or _furnizor.cfg != cfg:
        _furnizor = Furnizor(cfg)
    return _furnizor


def userinfo_din_token(
    token: dict[str, Any], cfg: Config, claims_access: dict[str, Any]
) -> dict[str, Any]:
    """Identitatea din ID token (Authlib), rolurile din access token."""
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
    realm = sorted(set((claims_access.get("realm_access") or {}).get("roles") or []))
    client = sorted(
        set(
            ((claims_access.get("resource_access") or {}).get(cfg.client_id) or {}).get("roles")
            or []
        )
    )
    return {
        "sub": sub,
        "nume": nume,
        "email": email,
        # doar un email verificat de Keycloak poate lega un cont vechi (app/conturi.py)
        "email_verificat": claims.get("email_verified") is True,
        "roluri_realm": realm,
        "roluri_client": client,
        "e_admin": cfg.rol_admin in realm or any(r in realm for r in ROLURI_ADMIN_EXTRA),
    }
