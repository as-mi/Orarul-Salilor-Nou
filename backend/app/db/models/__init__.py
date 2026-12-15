"""Toate modelele, importate aici ca metadata să fie completă (Alembic, diagrama schemei)."""
from .generator import (
    Activitate, ActivitateGrupa, ActivitateProfesor, CerintaCoprofesor, CerintaGrupa, CerintaPlan, CerintaProfesor, Disponibilitate, DisponibilitateStare,
    GenPlasare, GenRulare, GenVarianta, PachetConfig,
)
from .calendar import Eveniment, EvenimentPublic, RezervarePublic, RezervareSala
from .citire import CitireRand, CitireWeb
from .conturi import PermisiuneModel, SsoSesiune, User
from .nomenclatoare import Grupa, Materie, Perioada, Profesor, Sala
from .orar import Ora, OraGrupa, OraProfesor
from .timp import AncoraSaptamana, Setare, StructuraAn, SursaOrar, VersiuneOrar

__all__ = [
    "Activitate",
    "ActivitateGrupa",
    "ActivitateProfesor",
    "CerintaCoprofesor",
    "CerintaGrupa",
    "CerintaPlan",
    "CerintaProfesor",
    "Disponibilitate",
    "DisponibilitateStare",
    "Eveniment",
    "EvenimentPublic",
    "GenPlasare",
    "GenRulare",
    "GenVarianta",
    "PachetConfig",
    "AncoraSaptamana",
    "CitireRand",
    "CitireWeb",
    "Grupa",
    "Materie",
    "Ora",
    "OraGrupa",
    "OraProfesor",
    "Perioada",
    "PermisiuneModel",
    "RezervarePublic",
    "RezervareSala",
    "Profesor",
    "Sala",
    "Setare",
    "SsoSesiune",
    "StructuraAn",
    "SursaOrar",
    "VersiuneOrar",
    "User",
]
