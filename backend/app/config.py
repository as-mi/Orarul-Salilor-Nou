"""Configurarea aplicației, citită din mediu (`.env`)."""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    issuer: str | None
    client_id: str
    client_secret: str
    rol_admin: str
    secret: str
    backend_url: str
    frontend_url: str
    dev_user: bool
    #: Utilizatorul demo (ORAR_DEV_USER) e și admin, ca panoul de admin să meargă fără Keycloak.
    dev_admin: bool
    database_url: str
    #: Proxy-urile (IP-uri sau nume de host) de la care credem X-Forwarded-For, ex. `frontend`.
    proxy_ips: tuple[str, ...] = ()

    @property
    def sso_enabled(self) -> bool:
        """SSO-ul e pornit doar cu toate cele trei valori Keycloak prezente."""
        return bool(self.issuer and self.client_id and self.client_secret)

    @property
    def https(self) -> bool:
        """Site servit prin HTTPS (producția): cookie-urile devin `Secure`."""
        return self.backend_url.startswith("https://")

    @property
    def callback_url(self) -> str:
        """Redirect URI înregistrat în Keycloak pentru clientul `orarul-salilor-web`."""
        return f"{self.backend_url}/auth/callback"


def _build_config() -> Config:
    issuer = os.getenv("ORAR_SSO_ISSUER", "").strip().rstrip("/") or None
    secret = os.getenv("ORAR_SECRET", "").strip()
    if not secret:
        # Fără ORAR_SECRET, o cheie generată la pornire (toți se deloghează la repornire).
        secret = os.urandom(32).hex()
    return Config(
        issuer=issuer,
        client_id=os.getenv("ORAR_SSO_CLIENT_ID", "orarul-salilor-web").strip(),
        client_secret=os.getenv("ORAR_SSO_CLIENT_SECRET", "").strip(),
        rol_admin=os.getenv("ORAR_SSO_ROL_ADMIN", "cddd").strip() or "cddd",
        secret=secret,
        backend_url=os.getenv("ORAR_BACKEND_URL", "http://localhost:8347").strip().rstrip("/"),
        frontend_url=os.getenv("ORAR_FRONTEND_URL", "http://localhost:5173").strip().rstrip("/"),
        dev_user=_flag("ORAR_DEV_USER"),
        dev_admin=_flag("ORAR_DEV_ADMIN"),
        database_url=os.getenv(
            "ORAR_DATABASE_URL", "postgresql+psycopg://orar:orar@localhost:5432/orar"
        ).strip(),
        proxy_ips=tuple(x.strip() for x in os.getenv("ORAR_PROXY_IPS", "").split(",") if x.strip()),
    )


def _flag(nume: str) -> bool:
    return os.getenv(nume, "").strip().lower() in ("1", "true", "yes")


_config: Config | None = None


def load_config() -> Config:
    """Configurația, încărcată o singură dată (ca secretul de sesiune să rămână stabil)."""
    global _config
    if _config is None:
        _config = _build_config()
    return _config
