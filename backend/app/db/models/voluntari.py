"""Voluntarii ASMI: departamentele (cu culoarea lor, din „Customizează interfața”), trainingurile
făcute la alte departamente și departamentele puse din import pentru emailuri fără cont încă.

Un voluntar are un singur departament al lui (`USER.ID_DEPARTAMENT`), plus oricâte traininguri:
evenimentele unui departament le văd și cei care i-au făcut trainingul."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, true
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base

GRUP = "voluntari"


class Departament(Base):
    __tablename__ = "DEPARTAMENT"
    __table_args__ = ({"info": {"grup": GRUP}},)

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    #: Identificatorul din CSV-uri și din publicul evenimentelor („design-pr”); nu se schimbă.
    cheie: Mapped[str] = mapped_column("CHEIE", String(30), nullable=False, unique=True)
    nume: Mapped[str] = mapped_column("NUME", String(60), nullable=False)
    #: Culoare CSS #rrggbb.
    culoare: Mapped[str] = mapped_column("CULOARE", String(7), nullable=False)
    ordine: Mapped[int] = mapped_column("ORDINE", Integer, nullable=False, default=0, server_default="0")
    #: Un departament dezactivat nu mai poate fi ales, dar evenimentele și voluntarii lui rămân.
    activ: Mapped[bool] = mapped_column("ACTIV", Boolean, nullable=False, default=True, server_default=true())


class VoluntarTraining(Base):
    """Voluntarul a făcut trainingul departamentului: vede și evenimentele lui."""

    __tablename__ = "VOLUNTAR_TRAINING"
    __table_args__ = ({"info": {"grup": GRUP}},)

    id_user: Mapped[int] = mapped_column("ID_USER", Integer, ForeignKey("USER.ID", ondelete="CASCADE"), primary_key=True)
    id_departament: Mapped[int] = mapped_column(
        "ID_DEPARTAMENT", Integer, ForeignKey("DEPARTAMENT.ID", ondelete="CASCADE"), primary_key=True, index=True
    )


class DepartamentPresetat(Base):
    """Din importul voluntarilor, pentru un email care nu are încă cont: departamentul se pune la
    prima conectare (cu emailul verificat de SSO), apoi rândul dispare."""

    __tablename__ = "DEPARTAMENT_PRESETAT"
    __table_args__ = ({"info": {"grup": GRUP}},)

    #: Cu litere mici.
    email: Mapped[str] = mapped_column("EMAIL", String(180), primary_key=True)
    id_departament: Mapped[int] = mapped_column(
        "ID_DEPARTAMENT", Integer, ForeignKey("DEPARTAMENT.ID", ondelete="CASCADE"), nullable=False
    )
    creat_de: Mapped[str] = mapped_column("CREAT_DE", String(120), nullable=False)
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)
