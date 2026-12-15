"""Repartizarea profesorilor din echipa unei linii de plan pe activitățile ei (date pure).

Lacom și determinist, înaintea generării: generatorul primește apoi activități cu profesor fix.
- liniile cu cele mai puține variante (ore de acoperit / profesori în echipă) se repartizează
  primele;
- la fiecare activitate se alege, în ordine: un profesor care nu-și depășește orele disponibile;
  cel care ține deja aceeași disciplină la aceeași grupă (seminarul și laboratorul cu același om);
  cel cu cele mai puține ore din linia aceasta (împărțire egală în echipă); cel mai puțin încărcat
  față de cât e disponibil;
- limita `max_ore` a unui profesor într-o linie nu se depășește niciodată: dacă echipa se epuizează,
  activitatea rămâne fără profesor și apare în raport."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DeRepartizat:
    id: int
    linie: int
    #: Ore pe săptămână (o activitate bisăptămânală contează pe jumătate).
    ore: float
    grupa: int
    materie: int | None


@dataclass(frozen=True)
class Candidat:
    id: int
    max_ore: int | None = None


@dataclass
class Repartizare:
    alocari: dict[int, int] = field(default_factory=dict)
    neatribuite: list[int] = field(default_factory=list)
    incarcare: dict[int, float] = field(default_factory=dict)
    #: Profesorii cu mai multe ore de ținut decât ore disponibile.
    supraincarcati: list[int] = field(default_factory=list)


def repartizeaza(
    activitati: list[DeRepartizat],
    echipe: dict[int, list[Candidat]],
    incarcare_fixa: dict[int, float],
    capacitate: dict[int, int],
    deja: dict[tuple[int | None, int], set[int]] | None = None,
) -> Repartizare:
    """`incarcare_fixa`: orele deja de ținut (activități cu profesor ales); `capacitate`: orele
    disponibile pe săptămână; `deja`: (materie, grupă) → profesorii care țin deja acolo."""
    incarcare: dict[int, float] = defaultdict(float, incarcare_fixa)
    pe_linie: dict[tuple[int, int], float] = defaultdict(float)
    acolo: dict[tuple[int | None, int], set[int]] = defaultdict(set)
    for k, v in (deja or {}).items():
        acolo[k] |= v

    pe_linii: dict[int, list[DeRepartizat]] = defaultdict(list)
    for a in activitati:
        pe_linii[a.linie].append(a)

    def stramtoare(linie: int) -> tuple:
        ore = sum(a.ore for a in pe_linii[linie])
        return (-(ore / max(1, len(echipe.get(linie, [])))), linie)

    rez = Repartizare()
    for linie in sorted(pe_linii, key=stramtoare):
        candidati = echipe.get(linie, [])
        for a in sorted(pe_linii[linie], key=lambda x: (x.grupa, x.id)):
            posibili = [c for c in candidati if c.max_ore is None or pe_linie[(linie, c.id)] + a.ore <= c.max_ore]
            if not posibili:
                rez.neatribuite.append(a.id)
                continue

            def scor(c: Candidat) -> tuple:
                cap = capacitate.get(c.id, 0)
                return (
                    incarcare[c.id] + a.ore > cap,
                    c.id not in acolo[(a.materie, a.grupa)],
                    pe_linie[(linie, c.id)],
                    (incarcare[c.id] + a.ore) / max(1, cap),
                    c.id,
                )

            ales = min(posibili, key=scor).id
            rez.alocari[a.id] = ales
            incarcare[ales] += a.ore
            pe_linie[(linie, ales)] += a.ore
            acolo[(a.materie, a.grupa)].add(ales)
    rez.incarcare = dict(incarcare)
    rez.supraincarcati = sorted(p for p, o in incarcare.items() if o > capacitate.get(p, 0))
    return rez
