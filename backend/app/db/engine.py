"""Engine-ul și sesiunile. URL-ul vine din configurare (ORAR_DATABASE_URL)."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from ..config import load_config

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def creeaza_engine(url: str, **kw: object) -> Engine:
    engine = create_engine(url, pool_pre_ping=True, **kw)
    if engine.dialect.name == "sqlite":
        # SQLite nu impune cheile străine implicit; ON DELETE CASCADE din ORA_GRUPA depinde de ele.
        @event.listens_for(engine, "connect")
        def _fk(conn, _record):  # noqa: ANN001
            conn.execute("PRAGMA foreign_keys=ON")

    return engine


def engine() -> Engine:
    global _engine, _SessionLocal
    if _engine is None:
        _engine = creeaza_engine(load_config().database_url)
        _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def sesiune() -> Session:
    engine()
    assert _SessionLocal is not None
    return _SessionLocal()


def get_db() -> Iterator[Session]:
    """Dependență FastAPI: o sesiune pe cerere, închisă la final."""
    db = sesiune()
    try:
        yield db
    finally:
        db.close()
