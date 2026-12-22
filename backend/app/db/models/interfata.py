"""„Customizează interfața”: teme pe perioade pentru fundal și banda footerului, plus imaginile
încărcate pentru ele (ținute în bază: sunt mici și intră în backup)."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, LargeBinary, String, true
from sqlalchemy.orm import Mapped, deferred, mapped_column

from ..base import Base, check_in
from ..vocabular import DIRECTII_TEMA, MISCARI_TEMA, SURSE_TEMA, TEME_PREDEFINITE, TIPURI_IMAGINE, ZONE_TEMA

GRUP = "interfata"


class FisierInterfata(Base):
    __tablename__ = "FISIER_INTERFATA"
    __table_args__ = (check_in("TIP_MIME", TIPURI_IMAGINE, "tip_mime"), {"info": {"grup": GRUP}})

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    nume: Mapped[str] = mapped_column("NUME", String(160), nullable=False)
    tip_mime: Mapped[str] = mapped_column("TIP_MIME", String(20), nullable=False)
    #: Conținutul se citește doar când se servește imaginea, nu la listări.
    date: Mapped[bytes] = deferred(mapped_column("DATE", LargeBinary, nullable=False))
    marime: Mapped[int] = mapped_column("MARIME", Integer, nullable=False)
    latime: Mapped[int] = mapped_column("LATIME", Integer, nullable=False)
    inaltime: Mapped[int] = mapped_column("INALTIME", Integer, nullable=False)
    #: Același fișier încărcat de două ori e un singur rând.
    sha256: Mapped[str] = mapped_column("SHA256", String(64), nullable=False, unique=True)
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)


class TemaInterfata(Base):
    """O temă se vede cât timp data de azi cade în [DE_LA, PANA_LA]. Cu ANUAL contează doar ziua și
    luna (29.11 → 07.01 trece peste anul nou). Când se suprapun, câștigă perioada mai scurtă."""

    __tablename__ = "TEMA_INTERFATA"
    __table_args__ = (
        check_in("ZONA", ZONE_TEMA, "zona"),
        check_in("SURSA", SURSE_TEMA, "sursa"),
        check_in("CHEIE_PREDEFINITA", TEME_PREDEFINITE, "cheie_predefinita", nullable=True),
        check_in("MISCARE", MISCARI_TEMA, "miscare"),
        check_in("DIRECTIE", DIRECTII_TEMA, "directie"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    nume: Mapped[str] = mapped_column("NUME", String(80), nullable=False)
    zona: Mapped[str] = mapped_column("ZONA", String(10), nullable=False)
    activa: Mapped[bool] = mapped_column("ACTIVA", Boolean, nullable=False, default=True, server_default=true())
    de_la: Mapped[date] = mapped_column("DE_LA", Date, nullable=False)
    pana_la: Mapped[date] = mapped_column("PANA_LA", Date, nullable=False)
    anual: Mapped[bool] = mapped_column("ANUAL", Boolean, nullable=False, default=True, server_default=true())
    sursa: Mapped[str] = mapped_column("SURSA", String(12), nullable=False)
    cheie_predefinita: Mapped[str | None] = mapped_column("CHEIE_PREDEFINITA", String(20))
    id_fisier: Mapped[int | None] = mapped_column(
        "ID_FISIER", Integer, ForeignKey("FISIER_INTERFATA.ID", ondelete="SET NULL"), index=True
    )
    #: Text scris pe desen (de ex. pe dubiță: „CARAVANA EDU”).
    text: Mapped[str | None] = mapped_column("TEXT", String(40))
    #: Doar pe footer: desenul duce la adresa asta (de ex. sania → pagina campaniei de donații).
    link: Mapped[str | None] = mapped_column("LINK", String(300))
    miscare: Mapped[str] = mapped_column("MISCARE", String(12), nullable=False)
    directie: Mapped[str] = mapped_column("DIRECTIE", String(8), nullable=False, default="dreapta", server_default="dreapta")
    #: Cât durează o trecere / un ciclu al animației.
    durata_s: Mapped[int] = mapped_column("DURATA_S", Integer, nullable=False, default=20, server_default="20")
    inaltime_px: Mapped[int] = mapped_column("INALTIME_PX", Integer, nullable=False, default=48, server_default="48")
    #: Văl peste fundal, în procente, ca textul să rămână lizibil.
    estompare: Mapped[int] = mapped_column("ESTOMPARE", Integer, nullable=False, default=0, server_default="0")
    creat_de: Mapped[str] = mapped_column("CREAT_DE", String(120), nullable=False)
    actualizat_la: Mapped[datetime] = mapped_column("ACTUALIZAT_LA", DateTime, nullable=False)
