"""Tutoriatele pentru vizitatori (#33): ale campaniei active a semestrului afișat, sau, fără
campanie, cele citite de pe site-ul FMI (OCR), ca până acum."""
from __future__ import annotations

import json
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.interogari import perioada_efectiva
from ..db.models import (
    CampanieTutoriate, Grupa, Perioada, PozitieTutoriat, Sala, Tutor, Tutoriat, TutoriatAnunt, TutoriatExceptie, User,
)
from ..domain.personalizare import cheie
from ..domain.tutoriate import accepta_aplicatii, serii_lista
from . import schema as s
from .campanie import descrie_campanie
from .orar import Ierarhie

#: Stările în care o campanie își arată tutoriatele public.
STARI_PUBLICE = ("activ", "sesiune_incheiata")


def _hm(t) -> str:  # noqa: ANN001
    return t.strftime("%H:%M")


def cheie_tutoriat(t: Tutoriat) -> str:
    """Cheia din „Orarul meu” (USER.TUTORIATE_ALESE), aceeași ca pe orarul grupei."""
    return cheie({"materie": t.materie, "tip": "tutoriat", "zi": t.zi_saptamana, "inceput": _hm(t.ora_inceput),
                  "sfarsit": _hm(t.ora_sfarsit)})


def campania_publica(db: Session, p: Perioada | None) -> CampanieTutoriate | None:
    """Cea mai nouă campanie a semestrului, dacă e activă sau în sesiune încheiată; o campanie
    nouă (încă nepublicată) ascunde una încheiată."""
    if p is None:
        return None
    c = db.scalar(select(CampanieTutoriate).where(
        CampanieTutoriate.an_univ == p.an_univ, CampanieTutoriate.semestru == p.semestru,
    ).order_by(CampanieTutoriate.id_campanie.desc()).limit(1))
    return c if c is not None and c.stare in STARI_PUBLICE else None


def descrie_anunt(db: Session, a: TutoriatAnunt) -> s.Anunt:
    autor = db.get(User, a.id_autor) if a.id_autor else None
    return s.Anunt(id=a.id, text=a.text, autor=autor.nume if autor else None, creat_la=a.creat_la)


def descrie_exceptie(db: Session, e: TutoriatExceptie) -> s.Exceptie:
    sala = db.get(Sala, e.id_sala_noua) if e.id_sala_noua else None
    return s.Exceptie(
        id=e.id, data=e.data, fel=e.fel, data_noua=e.data_noua,
        inceput_nou=_hm(e.ora_inceput_noua) if e.ora_inceput_noua else None,
        sfarsit_nou=_hm(e.ora_sfarsit_noua) if e.ora_sfarsit_noua else None,
        sala_noua=sala.nume if sala else None, motiv=e.motiv,
    )


def saptamana(zi: date) -> tuple[date, date]:
    luni = zi - timedelta(days=zi.weekday())
    return luni, luni + timedelta(days=6)


def descrie_tutoriat(db: Session, t: Tutoriat, azi: date | None = None) -> s.TutoriatPublic:
    sala = db.get(Sala, t.id_sala) if t.id_sala else None
    poz = db.get(PozitieTutoriat, t.id_pozitie) if t.id_pozitie else None
    tutori = list(db.scalars(select(User.nume).join(Tutor, Tutor.id_user == User.id).where(Tutor.id_tutoriat == t.id_tutoriat).order_by(User.nume)))
    anunt = db.scalar(select(TutoriatAnunt).where(TutoriatAnunt.id_tutoriat == t.id_tutoriat)
                      .order_by(TutoriatAnunt.creat_la.desc(), TutoriatAnunt.id.desc()).limit(1))
    luni, duminica = saptamana(azi or date.today())
    exceptii = db.scalars(select(TutoriatExceptie).where(
        TutoriatExceptie.id_tutoriat == t.id_tutoriat, TutoriatExceptie.data.between(luni, duminica),
    ).order_by(TutoriatExceptie.data))
    serii = serii_lista(t.serii)
    an = poz.an_studiu if poz else (int(serii[0][0]) if serii and serii[0][:1].isdigit() else None)
    return s.TutoriatPublic(
        id=t.id_tutoriat, materie=t.materie, specializare=t.specializare, serii=serii, an_studiu=an, tutori=tutori,
        zi=t.zi_saptamana, inceput=_hm(t.ora_inceput), sfarsit=_hm(t.ora_sfarsit),
        sala=sala.nume if sala else None, sala_slug=sala.slug if sala else None,
        link_whatsapp=t.link_whatsapp, link_github=t.link_github, descriere=t.descriere,
        ultimul_anunt=descrie_anunt(db, anunt) if anunt else None,
        exceptii=[descrie_exceptie(db, e) for e in exceptii], cheie=cheie_tutoriat(t),
    )


def serie_mea(db: Session, u: User | None) -> s.SerieMea | None:
    g = db.get(Grupa, u.id_grupa) if u and u.id_grupa else None
    if g is None:
        return None
    serie = Ierarhie(db, g.an_universitar).serie(g.id_grupa)
    return s.SerieMea(specializare=serie.specializare, an_studiu=serie.an_studiu, serie=serie.numar) if serie else None


def tutoriate_publice(db: Session, u: User | None, azi: date | None = None) -> s.TutoriatePublice:
    p = perioada_efectiva(db)
    c = campania_publica(db, p)
    recrutare = next((r for r in db.scalars(select(CampanieTutoriate).where(CampanieTutoriate.stare == "recrutare_deschisa"))
                      if accepta_aplicatii(r.stare, r.termen_aplicare)), None)
    if c is not None:
        lista = db.scalars(select(Tutoriat).where(Tutoriat.id_campanie == c.id_campanie)
                           .order_by(Tutoriat.materie, Tutoriat.zi_saptamana, Tutoriat.ora_inceput))
        sursa = "campanie"
    elif p is not None:
        lista = db.scalars(select(Tutoriat).where(
            Tutoriat.an_univ == p.an_univ, Tutoriat.semestru == p.semestru, Tutoriat.id_campanie.is_(None),
        ).order_by(Tutoriat.materie, Tutoriat.ora_inceput))
        sursa = "ocr"
    else:
        lista, sursa = [], "nimic"
    tutoriate = [descrie_tutoriat(db, t, azi) for t in lista]
    return s.TutoriatePublice(
        campanie=descrie_campanie(db, c) if c else None,
        sursa=sursa if tutoriate or sursa == "campanie" else "nimic",
        tutoriate=tutoriate, serie_mea=serie_mea(db, u), recrutare_deschisa=recrutare is not None,
        termen_aplicare=descrie_campanie(db, recrutare).termen_aplicare if recrutare else None,
        alese=alese(u),
    )


def alese(u: User | None) -> list[str]:
    try:
        v = json.loads(u.tutoriate_alese) if u and u.tutoriate_alese else []
    except ValueError:
        return []
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


