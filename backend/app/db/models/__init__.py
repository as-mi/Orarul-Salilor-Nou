"""Toate modelele, importate aici ca metadata să fie completă (Alembic, diagrama schemei)."""
from .generator import (
    Activitate, ActivitateGrupa, ActivitateProfesor, CerintaCoprofesor, CerintaGrupa, CerintaPlan, CerintaProfesor, Disponibilitate, DisponibilitateStare,
    GenPlasare, GenRulare, GenVarianta, PachetConfig,
)
from .calendar import BannerEveniment, Eveniment, EvenimentPublic, RezervarePublic, RezervareSala
from .citire import CitireRand, CitireWeb, CorecturaOcr
from .conturi import OraAdaugata, PermisiuneModel, SsoSesiune, User
from .nomenclatoare import Grupa, Materie, Perioada, Profesor, Sala
from .interfata import FisierInterfata, TemaInterfata
from .orar import Ora, OraGrupa, OraProfesor
from .sesizari import Sesizare
from .tutoriate import (
    AplicatieDisponibilitate, AplicatieMaterie, AplicatieTutoriat, CampanieTutoriate, CertificatTutor, FormularIntrebare,
    PozitieTutoriat, Tutor, Tutoriat, TutoriatAnunt, TutoriatExceptie, TutoriatPlanificare,
)
from .abonamente import AbonamentCalendar
from .timp import AncoraSaptamana, Setare, StructuraAn, SursaOrar, VersiuneOrar

__all__ = [
    "AbonamentCalendar",
    "Activitate",
    "ActivitateGrupa",
    "ActivitateProfesor",
    "CerintaCoprofesor",
    "CerintaGrupa",
    "CerintaPlan",
    "CerintaProfesor",
    "Disponibilitate",
    "DisponibilitateStare",
    "BannerEveniment",
    "Eveniment",
    "EvenimentPublic",
    "GenPlasare",
    "GenRulare",
    "GenVarianta",
    "PachetConfig",
    "AncoraSaptamana",
    "CitireRand",
    "CitireWeb",
    "CorecturaOcr",
    "Grupa",
    "Materie",
    "Ora",
    "OraGrupa",
    "OraProfesor",
    "Perioada",
    "Tutoriat",
    "AplicatieDisponibilitate",
    "AplicatieMaterie",
    "AplicatieTutoriat",
    "CertificatTutor",
    "CampanieTutoriate",
    "FormularIntrebare",
    "PozitieTutoriat",
    "Tutor",
    "TutoriatAnunt",
    "TutoriatExceptie",
    "TutoriatPlanificare",
    "PermisiuneModel",
    "RezervarePublic",
    "RezervareSala",
    "Profesor",
    "Sala",
    "Sesizare",
    "FisierInterfata",
    "TemaInterfata",
    "Setare",
    "SsoSesiune",
    "OraAdaugata",
    "StructuraAn",
    "SursaOrar",
    "VersiuneOrar",
    "User",
]
