"""Rutele responsabililor de tutoriate: `/api/admin/tutoriate/*`."""
from __future__ import annotations

from fastapi import APIRouter

from . import mock
from . import schema as s

router = APIRouter(prefix="/tutoriate", tags=["admin tutoriate"])


# ---------------------------------------------------------------- campania


@router.get("/campanii", response_model=s.Campanii)
def campaniile() -> s.Campanii:
    return s.Campanii(campanii=[mock.CAMPANIE])


@router.post("/campanii", response_model=s.Campanie)
def campanie_noua(_body: s.CampanieNoua) -> s.Campanie:
    return mock.CAMPANIE


def _detaliu() -> s.StareCampanieDetaliu:
    return s.StareCampanieDetaliu(
        campanie=mock.CAMPANIE, tranzitii=["draft", "selectie_si_planificare"],
        pasi=[s.Pas(text="Adaugă cel puțin o poziție", facut=True)],
    )


@router.get("/campanie/{id_campanie}", response_model=s.StareCampanieDetaliu)
def campania(id_campanie: int) -> s.StareCampanieDetaliu:
    return _detaliu()


@router.put("/campanie/{id_campanie}", response_model=s.Campanie)
def modifica_campania(id_campanie: int, _body: s.CampanieModificare) -> s.Campanie:
    return mock.CAMPANIE


@router.post("/campanie/{id_campanie}/stare", response_model=s.StareCampanieDetaliu)
def schimba_starea(id_campanie: int, _body: s.Tranzitie) -> s.StareCampanieDetaliu:
    return _detaliu()


# ---------------------------------------------------------------- pozițiile


@router.get("/campanie/{id_campanie}/materii", response_model=s.MateriiOrar)
def materiile_din_orar(id_campanie: int) -> s.MateriiOrar:
    return s.MateriiOrar(materii=[s.MaterieOrar(
        id_materie=1, materie="ProgAlgo", specializare="INFO", an_studiu=1, serii=["13", "14"], id_pozitie=1,
    )])


@router.get("/campanie/{id_campanie}/pozitii", response_model=s.Pozitii)
def pozitiile(id_campanie: int) -> s.Pozitii:
    return s.Pozitii(pozitii=[mock.POZITIE])


@router.post("/campanie/{id_campanie}/pozitii", response_model=s.Pozitie)
def pozitie_noua(id_campanie: int, _body: s.PozitieNoua) -> s.Pozitie:
    return mock.POZITIE


@router.put("/pozitii/{id_pozitie}", response_model=s.Pozitie)
def modifica_pozitia(id_pozitie: int, _body: s.PozitieModificare) -> s.Pozitie:
    return mock.POZITIE


@router.delete("/pozitii/{id_pozitie}")
def sterge_pozitia(id_pozitie: int) -> dict:
    return {"ok": True}


# ---------------------------------------------------------------- formularul


def _intrebari() -> s.Intrebari:
    return s.Intrebari(intrebari=[mock.INTREBARE], editabil=True, nr_aplicatii=1)


@router.get("/campanie/{id_campanie}/intrebari", response_model=s.Intrebari)
def intrebarile(id_campanie: int) -> s.Intrebari:
    return _intrebari()


@router.post("/campanie/{id_campanie}/intrebari", response_model=s.Intrebari)
def intrebare_noua(id_campanie: int, _body: s.IntrebareNoua) -> s.Intrebari:
    return _intrebari()


@router.put("/campanie/{id_campanie}/intrebari/ordine", response_model=s.Intrebari)
def reordoneaza(id_campanie: int, _body: s.OrdineIntrebari) -> s.Intrebari:
    return _intrebari()


@router.put("/intrebari/{id_intrebare}", response_model=s.Intrebari)
def modifica_intrebarea(id_intrebare: int, _body: s.IntrebareNoua) -> s.Intrebari:
    return _intrebari()


@router.delete("/intrebari/{id_intrebare}", response_model=s.Intrebari)
def sterge_intrebarea(id_intrebare: int) -> s.Intrebari:
    return _intrebari()


# ---------------------------------------------------------------- aplicațiile


@router.get("/campanie/{id_campanie}/aplicatii", response_model=s.PaginaAplicatii)
def aplicatiile(id_campanie: int) -> s.PaginaAplicatii:
    return s.PaginaAplicatii(aplicatii=[mock.APLICATIE], total=1, pagina=1, pe_pagina=50)


@router.get("/aplicatii/{id_aplicatie}", response_model=s.AplicatieDetaliu)
def aplicatia(id_aplicatie: int) -> s.AplicatieDetaliu:
    return mock.APLICATIE


@router.put("/aplicatii/{id_aplicatie}", response_model=s.AplicatieDetaliu)
def evalueaza(id_aplicatie: int, _body: s.Evaluare) -> s.AplicatieDetaliu:
    return mock.APLICATIE


@router.put("/aplicatii/{id_aplicatie}/materii/{id_pozitie}", response_model=s.AplicatieDetaliu)
def decide_derogarea(id_aplicatie: int, id_pozitie: int, _body: s.DecizieDerogare) -> s.AplicatieDetaliu:
    return mock.APLICATIE


@router.put("/aplicatii/{id_aplicatie}/alocare", response_model=s.AplicatieDetaliu)
def aloca(id_aplicatie: int, _body: s.Alocare) -> s.AplicatieDetaliu:
    return mock.APLICATIE


# ---------------------------------------------------------------- planificarea


@router.post("/planificare", response_model=s.Rulare)
def porneste_planificarea(_body: s.PornireRulare) -> s.Rulare:
    return mock.RULARE


@router.get("/planificare/{id_rulare}", response_model=s.Rulare)
def rularea(id_rulare: int) -> s.Rulare:
    return mock.RULARE


@router.get("/campanie/{id_campanie}/planificare", response_model=s.Rulare | None)
def ultima_rulare(id_campanie: int) -> s.Rulare | None:
    return mock.RULARE


@router.post("/planificare/{id_rulare}/anuleaza", response_model=s.Rulare)
def anuleaza_rularea(id_rulare: int) -> s.Rulare:
    return mock.RULARE


@router.post("/campanie/{id_campanie}/verifica", response_model=s.RezultatVerificare)
def verifica(id_campanie: int, _body: s.VerificareMutare) -> s.RezultatVerificare:
    return s.RezultatVerificare(conflicte=[], acoperire=[mock.ACOPERIRE])


@router.post("/campanie/{id_campanie}/publica", response_model=s.RezultatPublicare)
def publica(id_campanie: int, _body: s.Publicare) -> s.RezultatPublicare:
    return s.RezultatPublicare(publicate=1, campanie=mock.CAMPANIE)
