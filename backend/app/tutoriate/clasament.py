"""Clasamentul candidaților unei materii după criteriile de selecție ale campaniei. Doar citiri,
fără rute: îl folosesc și selecția (`criterii.py`), și planificarea (`date.py`)."""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.models import AplicatieMaterie, AplicatieTutoriat, CampanieTutoriate, Grupa, Materie, PozitieTutoriat, User
from ..domain.criterii import Candidat, din_json, ordoneaza
from ..domain.tutoriate import ore_practica_maxime, poate_fi_alocat, stare_la_materie
from . import schema as s


def materiile_candidatilor(db: Session, aplicatii: list[int]) -> dict[int, list[s.MaterieCandidat]]:
    """Pe aplicație, toate materiile alese, cu nota, profesorul, sala și starea (#62)."""
    rez: dict[int, list[s.MaterieCandidat]] = defaultdict(list)
    if not aplicatii:
        return rez
    for am, stare, p, m in db.execute(
        select(AplicatieMaterie, AplicatieTutoriat.stare, PozitieTutoriat, Materie)
        .join(AplicatieTutoriat, AplicatieTutoriat.id_aplicatie == AplicatieMaterie.id_aplicatie)
        .join(PozitieTutoriat, PozitieTutoriat.id_pozitie == AplicatieMaterie.id_pozitie)
        .outerjoin(Materie, Materie.id_materie == PozitieTutoriat.id_materie)
        .where(AplicatieMaterie.id_aplicatie.in_(aplicatii))
    ):
        rez[am.id_aplicatie].append(s.MaterieCandidat(
            id_pozitie=p.id_pozitie, materie=m.nume if m else "?", specializare=p.specializare,
            an_studiu=p.an_studiu, nota=am.nota_obtinuta, profesor=am.profesor, tip_sala=am.tip_sala,
            stare=stare_la_materie(stare, am.decizie),
        ))
    return {k: sorted(v, key=lambda x: x.materie.lower()) for k, v in rez.items()}


def candidatii_pozitiei(db: Session, p: PozitieTutoriat, criterii: tuple[str, ...]) -> list[s.CandidatPozitie]:
    """Toți aplicanții care au ales materia (orice stare), de la cel mai potrivit."""
    nr_materii = dict(db.execute(
        select(AplicatieMaterie.id_aplicatie, func.count()).group_by(AplicatieMaterie.id_aplicatie)
        .where(AplicatieMaterie.id_aplicatie.in_(
            select(AplicatieMaterie.id_aplicatie).where(AplicatieMaterie.id_pozitie == p.id_pozitie)))
    ).all())
    randuri = db.execute(
        select(AplicatieMaterie, AplicatieTutoriat, User, Grupa)
        .join(AplicatieTutoriat, AplicatieTutoriat.id_aplicatie == AplicatieMaterie.id_aplicatie)
        .join(User, User.id == AplicatieTutoriat.id_user)
        .outerjoin(Grupa, Grupa.id_grupa == func.coalesce(AplicatieTutoriat.id_grupa, User.id_grupa))
        .where(AplicatieMaterie.id_pozitie == p.id_pozitie)
    ).all()
    dupa_id = {a.id_aplicatie: (m, a, u, g) for m, a, u, g in randuri}
    ordonati = ordoneaza([Candidat(a.id_aplicatie, m.nota_obtinuta, a.ore_practica, nr_materii.get(a.id_aplicatie, 1),
                                   a.punctaj) for m, a, _u, _g in randuri], criterii)
    materii = materiile_candidatilor(db, list(dupa_id))
    rez = []
    for rang, c in enumerate(ordonati, start=1):
        m, a, u, g = dupa_id[c.id_aplicatie]
        rez.append(s.CandidatPozitie(
            rang=rang, id_aplicatie=a.id_aplicatie, nume=u.nume, grupa=g.nume if g else None,
            stare=stare_la_materie(a.stare, m.decizie),
            nota=m.nota_obtinuta, profesor=m.profesor, ore_practica=a.ore_practica,
            ore_practica_maxime=ore_practica_maxime(g.specializare if g else None, g.an_studiu if g else None),
            nr_materii=c.nr_materii, materii=materii.get(a.id_aplicatie, []),
            punctaj=a.punctaj, poate_fi_alocat=poate_fi_alocat(bool(m.eligibil), bool(m.fortat), m.stare_derogare),
            alocat=m.alocat,
        ))
    return rez


def ordinea_candidatilor(db: Session, c: CampanieTutoriate) -> dict[int, list[int]]:
    """Pe fiecare poziție, conturile candidaților (id_user) în ordinea criteriilor, pentru planificare."""
    criterii = din_json(c.criterii)
    rez: dict[int, list[int]] = {}
    for p in db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie)):
        utilizatori = dict(db.execute(
            select(AplicatieTutoriat.id_aplicatie, AplicatieTutoriat.id_user)
            .join(AplicatieMaterie, AplicatieMaterie.id_aplicatie == AplicatieTutoriat.id_aplicatie)
            .where(AplicatieMaterie.id_pozitie == p.id_pozitie)
        ).all())
        rez[p.id_pozitie] = [utilizatori[x.id_aplicatie] for x in candidatii_pozitiei(db, p, criterii)]
    return rez
