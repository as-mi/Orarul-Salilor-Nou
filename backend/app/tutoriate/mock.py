"""Răspunsurile mock ale contractului (#18): forma finală a fiecărui răspuns, cu date de
exemplu. Rutele încă neimplementate le întorc, ca paginile să se poată face în paralel; fiecare
issue care implementează o rută o scoate de aici."""
from __future__ import annotations

from datetime import date, datetime

from . import schema as s

ACUM = datetime(2026, 10, 1, 12, 0)

CAMPANIE = s.Campanie(
    id=1, an_univ="2026-2027", semestru=1, stare="recrutare_deschisa",
    praguri=s.Praguri(unu=80, doi=90, trei=95), creat_de="Responsabil", creat_la=ACUM,
    nr_pozitii=1, nr_aplicatii=1, nr_aplicatii_noi=1,
)
POZITIE = s.Pozitie(
    id=1, id_materie=1, materie="ProgAlgo", specializare="INFO", an_studiu=1, serii=["13", "14"],
    nr_tutoriate=2, prag=90, prag_override=None, motiv_prag=None, nr_tutori=0,
)
INTREBARE = s.Intrebare(id=1, ordine=1, tip="text", text="De ce vrei să fii tutore?", obligatorie=True, optiuni=[])
MATERIE_APLICATIE = s.MaterieAplicatie(
    id_pozitie=1, materie="ProgAlgo", eligibil=True, stare_derogare=None, justificare=None, fortat=False, alocat=False,
)
SLOT = s.SlotDisponibilitate(zi="Luni", slot=8, stare="nu_pot")
APLICATIE_MEA = s.AplicatieMea(
    id=1, stare="in_asteptare", raspunsuri={"1": "Îmi place să explic."}, materii=[MATERIE_APLICATIE],
    disponibilitate=[SLOT], modificat_la=ACUM,
)
APLICATIE = s.AplicatieDetaliu(
    id=1, nume="Ana Popescu", email="ana@s.unibuc.ro", grupa="Grupa 231", an_studiu=2, stare="in_asteptare",
    eligibil=True, derogare_ceruta=False, materii=[MATERIE_APLICATIE], nr_nu_pot=1, nr_nu_prefer=0,
    modificat_la=ACUM, raspunsuri=[s.RaspunsAfisat(intrebare=INTREBARE.text, raspuns="Îmi place să explic.")],
    disponibilitate=[SLOT], nota=None,
)
SEDINTA = s.Sedinta(id_pozitie=1, materie="ProgAlgo", id_tutor=1, tutor="Ana Popescu", zi="Marti", slot=14)
ACOPERIRE = s.AcoperireMaterie(
    id_pozitie=1, materie="ProgAlgo", nr_tutoriate=1, prag=80, procent=86.5, sub_prag=False, grupe_neacoperite=[],
)
REZULTAT = s.RezultatPlanificare(fezabil=True, sedinte=[SEDINTA], penalizare=3, acoperire=[ACOPERIRE], mesaj=None)
RULARE = s.Rulare(id=1, stare="terminata", progres=100, mesaj=None, creat_la=ACUM, terminat_la=ACUM, rezultat=REZULTAT)
ANUNT = s.Anunt(id=1, text="Săptămâna asta: recursivitate.", autor="Ana Popescu", creat_la=ACUM)
EXCEPTIE = s.Exceptie(
    id=1, data=date(2026, 10, 13), fel="anulat", data_noua=None, inceput_nou=None, sfarsit_nou=None,
    sala_noua=None, motiv="Examen parțial",
)
TUTORIAT = s.TutoriatPublic(
    id=1, materie="ProgAlgo", specializare="INFO", serii=["13", "14"], an_studiu=1, tutori=["Ana Popescu"],
    zi="Marti", inceput="14:00", sfarsit="16:00", sala="S.211", sala_slug="s-211",
    link_whatsapp="https://chat.whatsapp.com/exemplu", link_github="https://github.com/asmi/progalgo",
    descriere=None, ultimul_anunt=ANUNT, exceptii=[], cheie="t:1",
)
TUTORIAT_MEU = s.TutoriatMeu(
    **TUTORIAT.model_dump(), urmatoarea_sedinta=ACUM, anunturi=[ANUNT], toate_exceptiile=[EXCEPTIE],
)
