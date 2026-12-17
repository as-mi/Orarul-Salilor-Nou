"""Abonamentele la calendar: un link secret care întoarce mereu orarul curent ca `.ics`.

Google / Apple / Outlook descarcă feed-ul de pe serverele lor, fără cookie, deci linkul e
singura cheie. Abonamentul ține doar ce trebuie ca să refacă exportul: ce orar (grupă, sală,
profesor), semigrupa și personalizarea de la momentul abonării. Nicio dată personală.
Excepție: abonamentul la „Orarul meu” (`CONTEXT = meu`) ține doar contul, iar feed-ul
reface la fiecare cerere orarul personalizat al contului.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, check_in

GRUP = "abonamente"
#: Orarele care se pot exporta (ca în `/api/orar/<context>/<slug>`), plus „Orarul meu” și
#: Calendarul ASMI (`asmi`, cu varianta în SLUG: public / voluntari / cddd).
CONTEXTE = ("grupa", "sala", "profesor", "meu", "asmi")


class AbonamentCalendar(Base):
    __tablename__ = "ABONAMENT_CALENDAR"
    __table_args__ = (
        check_in("CONTEXT", CONTEXTE, "context"),
        {"info": {"grup": GRUP}},
    )

    id_abonament: Mapped[int] = mapped_column("ID_ABONAMENT", Integer, primary_key=True)
    #: Partea secretă din link (`/api/export/abonamente/<token>.ics`).
    token: Mapped[str] = mapped_column("TOKEN", String(64), nullable=False, unique=True)
    #: Configurația normalizată, hash-uită: aceeași alegere primește același link.
    amprenta: Mapped[str] = mapped_column("AMPRENTA", String(64), nullable=False, unique=True)
    context: Mapped[str] = mapped_column("CONTEXT", String(10), nullable=False)
    slug: Mapped[str] = mapped_column("SLUG", String(200), nullable=False)
    semigrupa: Mapped[str | None] = mapped_column("SEMIGRUPA", String(8))
    #: Cheile activităților ascunse (JSON), ca în `Personalizare.tsx`.
    ascunse: Mapped[str] = mapped_column("ASCUNSE", Text, nullable=False, default="[]")
    #: Tutoriatele alese (JSON): ele sunt ascunse implicit.
    tutoriate_alese: Mapped[str] = mapped_column("TUTORIATE_ALESE", Text, nullable=False, default="[]")
    #: Orele ca evenimente pe toată ziua, cu ora în titlu (bifa din meniul „Exportă”).
    toata_ziua: Mapped[bool] = mapped_column(
        "TOATA_ZIUA", Boolean, nullable=False, default=False, server_default=false()
    )
    #: „Orarul meu”: contul al cărui orar personalizat îl întoarce feed-ul; Calendarul ASMI pe rol:
    #: contul al cărui rol se reverifică la fiecare cerere.
    id_user: Mapped[int | None] = mapped_column(
        "ID_USER", Integer, ForeignKey("USER.ID", ondelete="CASCADE"), index=True
    )
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False, server_default=func.now())
    #: Ultima descărcare a feed-ului (abonamentele necitite de mult se pot curăța).
    citit_la: Mapped[datetime | None] = mapped_column("CITIT_LA", DateTime)
