"""Sesizările: probleme din orar semnalate de vizitatori (cu sau fără cont), tratate din panou."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, check_in
from ..vocabular import STARI_SESIZARE

GRUP = "sesizari"


class Sesizare(Base):
    """`ACTIVITATE` e descrierea activității vizate, luată la trimitere: rândul din ORA dispare la
    următoarea încărcare (ID_ORA devine NULL), dar cine tratează sesizarea trebuie să înțeleagă
    în continuare despre ce era vorba."""

    __tablename__ = "SESIZARE"
    __table_args__ = (
        check_in("STARE", STARI_SESIZARE, "stare"),
        Index(None, "STARE", "CREAT_LA"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)
    stare: Mapped[str] = mapped_column("STARE", String(10), nullable=False, default="noua", server_default="noua")
    #: Orarul de pe care a fost trimisă: `grupa/grupa-141`, `sala/amf-501`, `profesor/stan-f`.
    pagina: Mapped[str] = mapped_column("PAGINA", String(200), nullable=False)
    id_ora: Mapped[int | None] = mapped_column(
        "ID_ORA", Integer, ForeignKey("ORA.ID_ORA", ondelete="SET NULL"), index=True
    )
    activitate: Mapped[str | None] = mapped_column("ACTIVITATE", String(300))
    mesaj: Mapped[str] = mapped_column("MESAJ", Text, nullable=False)
    #: Cine a trimis-o, dacă era conectat.
    id_user: Mapped[int | None] = mapped_column(
        "ID_USER", Integer, ForeignKey("USER.ID", ondelete="SET NULL"), index=True
    )
    #: Opțional, doar pentru vizitatori: un email sau un nume la care li se poate răspunde.
    contact: Mapped[str | None] = mapped_column("CONTACT", String(180))
    tratata_de: Mapped[str | None] = mapped_column("TRATATA_DE", String(120))
    tratata_la: Mapped[datetime | None] = mapped_column("TRATATA_LA", DateTime)
    nota: Mapped[str | None] = mapped_column("NOTA", String(500))
