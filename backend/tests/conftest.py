"""Teste pe SQLite în memorie, cu aceleași modele. Panoul de admin primește un cookie semnat."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import COOKIE_NAME, _payload, _serializer
from app.config import load_config
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.engine import creeaza_engine, get_db
from app.main import app


@pytest.fixture
def db_engine():
    # o singură conexiune, partajată între firele TestClient: baza în memorie persistă
    engine = creeaza_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(db_engine) -> Session:
    s = sessionmaker(bind=db_engine, expire_on_commit=False)()
    yield s
    s.close()


def _cookie(
    e_admin: bool,
    *,
    sub: str = "t",
    nume: str = "Test",
    email: str | None = "t@asmi.ro",
    realm: list[str] | None = None,
    client: list[str] | None = None,
    email_verificat: bool = True,
) -> str:
    user = {
        "sub": sub, "nume": nume, "email": email, "email_verificat": email_verificat,
        "roluri_realm": realm or [], "roluri_client": client or [], "e_admin": e_admin, "id_token": None,
    }
    return _serializer(load_config().secret).dumps(_payload(user))


@pytest.fixture
def fa_cookie():
    """Cookie de sesiune pentru un cont oarecare: `fa_cookie(False, sub="ana", client=["structura"])`."""
    return _cookie


@pytest.fixture
def client(db_engine):
    Local = sessionmaker(bind=db_engine, expire_on_commit=False)

    def _db():
        s = Local()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _db
    c = TestClient(app)
    c.cookies.set(COOKIE_NAME, _cookie(True))
    yield c
    app.dependency_overrides.clear()


@pytest.fixture
def cookie_student() -> str:
    return _cookie(False)
