"""#18: contractul API. Fiecare rută apare în OpenAPI cu schema ei, iar răspunsurile au forma
DTO-ului declarat (mock sau real)."""
from __future__ import annotations

import re

from app.main import app
from app.tutoriate import schema as s

PUBLICE = {
    ("get", "/api/tutoriate/campanie"): "TutoriatePublice",
    ("get", "/api/tutoriate/aplica"): "Formular",
    ("post", "/api/tutoriate/aplica"): "AplicatieMea",
    ("get", "/api/tutoriate/mele"): "TutoriateleMele",
    ("put", "/api/tutoriate/{id_tutoriat}"): "TutoriatMeu",
}
ADMIN = {
    ("get", "/api/admin/tutoriate/campanii"): "Campanii",
    ("post", "/api/admin/tutoriate/campanii"): "Campanie",
    ("get", "/api/admin/tutoriate/campanie/{id_campanie}"): "StareCampanieDetaliu",
    ("post", "/api/admin/tutoriate/campanie/{id_campanie}/stare"): "StareCampanieDetaliu",
    ("get", "/api/admin/tutoriate/campanie/{id_campanie}/materii"): "MateriiOrar",
    ("get", "/api/admin/tutoriate/campanie/{id_campanie}/pozitii"): "Pozitii",
    ("get", "/api/admin/tutoriate/campanie/{id_campanie}/intrebari"): "Intrebari",
    ("get", "/api/admin/tutoriate/campanie/{id_campanie}/aplicatii"): "PaginaAplicatii",
    ("get", "/api/admin/tutoriate/aplicatii/{id_aplicatie}"): "AplicatieDetaliu",
    ("post", "/api/admin/tutoriate/planificare"): "Rulare",
    ("get", "/api/admin/tutoriate/planificare/{id_rulare}"): "Rulare",
    ("post", "/api/admin/tutoriate/campanie/{id_campanie}/publica"): "RezultatPublicare",
}


def _schema_raspuns(openapi: dict, metoda: str, cale: str) -> str:
    rasp = openapi["paths"][cale][metoda]["responses"]["200"]["content"]["application/json"]["schema"]
    return rasp["$ref"].rsplit("/", 1)[-1]


def test_rutele_apar_in_openapi_cu_schemele_finale():
    openapi = app.openapi()
    for (metoda, cale), model in {**PUBLICE, **ADMIN}.items():
        assert _schema_raspuns(openapi, metoda, cale) == model, cale


def test_fiecare_dto_e_in_openapi():
    componente = app.openapi()["components"]["schemas"]
    for nume in ("Campanie", "Pozitie", "Intrebare", "AplicatieDetaliu", "SlotDisponibilitate", "Rulare",
                 "RezultatPlanificare", "AcoperireMaterie", "Exceptie", "Anunt", "TutoriatPublic"):
        assert nume in componente, nume


def test_raspunsurile_au_forma_dto_ului(client):
    """Răspunsurile GET se validează cu modelul lor (forma, nu valorile)."""
    for (metoda, cale), model in {**PUBLICE, **ADMIN}.items():
        if metoda != "get":
            continue
        r = client.get(re.sub(r"\{[^}]+\}", "1", cale))
        if r.status_code == 200:
            getattr(s, model).model_validate(r.json())
