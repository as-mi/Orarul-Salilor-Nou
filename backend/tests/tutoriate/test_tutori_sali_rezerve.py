"""Regulile campaniei ASMI: până la 3 tutori pe tutoriat, cât mai mulți tutori repartizați (întâi
cei cu ore de practică), prietenii împreună (dar după acoperire), o sală liberă de tipul cerut în
fiecare slot și 1–2 variante de rezervă pentru fiecare tutoriat."""
from __future__ import annotations

from app.tutoriate.planificare import GrupaTinta, Pozitie, Sali, Sedinta, Tutor, planifica, tip_sala, tutoriate
from app.tutoriate.publicare import conflicte
from app.tutoriate.rezerve import Rezerva, propune

from .test_planificare import SLOTURI, TOATE, ZILE, _inst

A, B, C = ("Luni", 10), ("Marti", 12), ("Joi", 14)


def _doar(*sloturi) -> frozenset:
    return frozenset(TOATE - set(sloturi))


def _sali(implicit=Sali(5, 5), **pe_slot) -> dict:
    """Sălile pe oră (#46); `Luni_10=…` dă aceeași valoare orelor 10 și 11 (intervalul 10–12)."""
    return {(z, h): pe_slot.get(f"{z}_{h - (h - SLOTURI[0]) % 2}", implicit) for z in ZILE for h in range(8, 21)}


def test_un_tutoriat_are_cel_mult_trei_tutori_si_sunt_folositi_cat_mai_multi():
    tutori = [Tutor(i, f"T{i}") for i in range(5)]
    r = planifica(_inst([Pozitie(1, "ProgAlgo", 1, tuple(range(5)))], tutori), timp=10)
    grupuri = tutoriate(r.sedinte)
    assert r.fezabil and len(grupuri) == 1 and len(next(iter(grupuri.values()))) == 3


def test_tutorii_cu_ore_de_practica_au_prioritate():
    tutori = [Tutor(1, "Fără ore"), Tutor(2, "Cu ore", ore_practica=80)]
    r = planifica(_inst([Pozitie(1, "ProgAlgo", 1, (1, 2))], tutori, max_tutori=1), timp=10)
    assert [s.id_tutor for s in r.sedinte] == [2]


def test_nu_un_tutore_la_toate_materiile():
    # A poate oriunde; B, C, D doar câte un slot, fiecare la altă materie
    pozitii = [Pozitie(i, f"M{i}", 1, (0, i)) for i in (1, 2, 3)]
    tutori = [Tutor(0, "A")] + [Tutor(i, f"T{i}", nu_pot=_doar(s)) for i, s in zip((1, 2, 3), (A, B, C), strict=True)]
    r = planifica(_inst(pozitii, tutori, max_tutori=1), timp=10)
    assert r.fezabil and {s.id_tutor for s in r.sedinte} == {1, 2, 3}


def test_prietenii_tin_impreuna():
    tutori = [Tutor(1, "Ana", prieteni=frozenset({2})), Tutor(2, "Bogdan"), Tutor(3, "Carla"), Tutor(4, "Dan")]
    r = planifica(_inst([Pozitie(1, "ProgAlgo", 2, (1, 2, 3, 4))], tutori), timp=10)
    assert r.fezabil and any({1, 2} <= set(ts) for ts in tutoriate(r.sedinte).values())


def test_prieteniile_cedeaza_in_fata_acoperirii():
    # prietenii pot împreună doar în A, dar grupa e liberă doar în B: ține tutorele care poate în B
    grupa = GrupaTinta(1, "Grupa 131", 25, ocupat=_doar(B))
    tutori = [Tutor(1, "Ana", nu_pot=_doar(A), prieteni=frozenset({2})), Tutor(2, "Bogdan", nu_pot=_doar(A, B))]
    r = planifica(_inst([Pozitie(1, "Analiza", 1, (1, 2), grupe=(grupa,))], tutori), timp=10)
    assert r.fezabil and [(s.id_tutor, s.zi, s.slot) for s in r.sedinte] == [(2, *B)]


def test_materia_cu_un_tutoriat_e_convenabila_pentru_toate_seriile():
    serii = (GrupaTinta(1, "Seria 10", 30, ocupat=_doar(A, B)), GrupaTinta(2, "Seria 11", 30, ocupat=_doar(B, C)),
             GrupaTinta(3, "Seria 12", 30, ocupat=_doar(A, B, C)))
    r = planifica(_inst([Pozitie(1, "Algebra", 1, (1,), grupe=serii)], [Tutor(1, "Ana")]), timp=10)
    assert r.fezabil and [(s.zi, s.slot) for s in r.sedinte] == [B]


def test_fara_sala_libera_slotul_nu_se_foloseste():
    t = Tutor(1, "Ana", nu_pot=_doar(A, B))
    r = planifica(_inst([Pozitie(1, "ProgAlgo", 1, (1,))], [t], sali=_sali(Luni_10=Sali(0, 0))), timp=10)
    assert [(s.zi, s.slot) for s in r.sedinte] == [B]


def test_laboratorul_cere_un_laborator_liber():
    t = Tutor(1, "Ana", nu_pot=_doar(A, B))
    p = Pozitie(1, "ProgAlgo", 1, (1,), laborator=frozenset({1}))
    r = planifica(_inst([p], [t], sali=_sali(Luni_10=Sali(4, 0))), timp=10)
    assert [(s.zi, s.slot) for s in r.sedinte] == [B] and tip_sala(p, [1]) == "laborator"


def test_doua_tutoriate_nu_impart_ultima_sala():
    tutori = [Tutor(i, f"T{i}", nu_pot=_doar(A, B)) for i in (1, 2)]
    pozitii = [Pozitie(1, "M1", 1, (1,)), Pozitie(2, "M2", 1, (2,))]
    inst = _inst(pozitii, tutori, sali=_sali(implicit=Sali(1, 0)))
    r = planifica(inst, timp=10)
    assert r.fezabil and len({(s.zi, s.slot) for s in r.sedinte}) == 2
    gresit = [Sedinta(1, 1, *A), Sedinta(2, 2, *A)]
    assert any("sunt libere doar 1 săli" in c.motiv for c in conflicte(inst, gresit))


def test_fiecare_tutoriat_are_variante_de_rezerva_valide():
    grupa = GrupaTinta(1, "Grupa 131", 25, ocupat=_doar(A, B, C))
    t = Tutor(1, "Ana", nu_prefer=frozenset({C}))
    inst = _inst([Pozitie(1, "ProgAlgo", 1, (1,), grupe=(grupa,))], [t], sali=_sali())
    [prop] = propune(inst, [Sedinta(1, 1, *A)])
    assert prop.rezerve == (Rezerva(*B), Rezerva(*C))  # C e „Nu prefer”: ultima
    assert prop.tip_sala == "seminar"


def test_rezerva_respecta_tutorii_si_salile():
    t1, t2 = Tutor(1, "Ana", nu_pot=_doar(A, B, C)), Tutor(2, "Bogdan", nu_pot=_doar(A, C))
    inst = _inst([Pozitie(1, "ProgAlgo", 1, (1, 2))], [t1, t2], sali=_sali(Joi_14=Sali(0, 0)))
    [prop] = propune(inst, [Sedinta(1, 1, *A), Sedinta(1, 2, *A)])
    assert prop.tutori == (1, 2) and prop.rezerve == ()  # B: Bogdan nu poate; C: nicio sală


def test_fara_rezerva_perfecta_vin_cele_care_pierd_cele_mai_putine_grupe():
    # grupa 1 e liberă doar în A; grupa 2 și în B; în C ambele au oră
    g1, g2 = GrupaTinta(1, "Grupa 131", 25, ocupat=_doar(A)), GrupaTinta(2, "Grupa 132", 25, ocupat=_doar(A, B))
    t = Tutor(1, "Ana", nu_pot=_doar(A, B, C))
    inst = _inst([Pozitie(1, "Algebra", 1, (1,), grupe=(g1, g2))], [t])
    [prop] = propune(inst, [Sedinta(1, 1, *A)])
    assert prop.rezerve == (Rezerva(*B, ("Grupa 131",)), Rezerva(*C, ("Grupa 131", "Grupa 132")))


def test_pozitiile_fara_candidati_raman_neplanificate_fara_sa_blocheze_restul():
    grupa = GrupaTinta(1, "Grupa 131", 25)
    pozitii = [Pozitie(1, "ProgAlgo", 1, (1,), grupe=(grupa,)), Pozitie(2, "AlgorithmProgr", 2, (), grupe=(grupa,))]
    r = planifica(_inst(pozitii, [Tutor(1, "Ana")]), timp=10)
    assert r.fezabil and len(tutoriate(r.sedinte)) == 1
    assert "fără candidați, de gestionat manual: AlgorithmProgr" in r.mesaj
    assert {a.id_pozitie for a in r.acoperire} == {1, 2}


# ---------------------------------------------------------------- grila din oră în oră (#46)

ORE = tuple(range(8, 20))  # începuturile tutoriatelor de 2 ore: 8–10 … 19–21


def test_un_tutor_nu_tine_doua_tutoriate_care_se_suprapun():
    # Ana poate doar marți 10–13: încap 10–12 și 11–13, dar se suprapun; ține unul singur
    toate = frozenset((z, s) for z in ZILE for s in ORE)
    ana = Tutor(1, "Ana", nu_pot=toate - {("Marti", 10), ("Marti", 11)})
    inst = _inst([Pozitie(1, "M1", 1, (1,)), Pozitie(2, "M2", 1, (1,))], [ana])
    inst = type(inst)(**{**inst.__dict__, "sloturi": ORE})
    r = planifica(inst, timp=10)
    assert len(r.sedinte) <= 1
    suprapuse = [Sedinta(1, 1, "Marti", 10), Sedinta(2, 1, "Marti", 11)]
    assert any("se suprapun" in c.motiv for c in conflicte(inst, suprapuse))


def test_tutoriatul_poate_incepe_la_o_ora_impara():
    # grupa are ore 8–11 și 13–15: singurul loc e 11–13
    grupa = GrupaTinta(1, "Grupa 141", 25, ocupat=frozenset(("Luni", s) for s in ORE if s not in (11,)))
    inst = _inst([Pozitie(1, "Analiza", 1, (1,), grupe=(grupa,))], [Tutor(1, "Ana")])
    inst = type(inst)(**{**inst.__dict__, "sloturi": ORE, "zile": ("Luni",)})
    r = planifica(inst, timp=10)
    assert r.fezabil and [(s.zi, s.slot) for s in r.sedinte] == [("Luni", 11)]


def test_salile_se_verifica_in_fiecare_ora_a_tutoriatului():
    # o singură sală, ocupată de 10–12 (M1): 11–13 nu mai are sală în ora 11
    inst = _inst([Pozitie(1, "M1", 1, (1,)), Pozitie(2, "M2", 1, (2,))], [Tutor(1, "A"), Tutor(2, "B")],
                 sali={("Luni", h): Sali(1, 0) for h in range(8, 21)})
    inst = type(inst)(**{**inst.__dict__, "sloturi": ORE})
    gresit = [Sedinta(1, 1, "Luni", 10), Sedinta(2, 2, "Luni", 11)]
    assert any("sunt libere doar 1 săli" in c.motiv for c in conflicte(inst, gresit))
    assert not conflicte(inst, [Sedinta(1, 1, "Luni", 10), Sedinta(2, 2, "Luni", 12)])


def test_disponibilitatea_pe_ore_blocheaza_tutoriatele_care_o_ating():
    from app.tutoriate.planificare import inceputuri_atinse

    assert inceputuri_atinse({("Joi", 15)}, ORE, 2) == {("Joi", 14), ("Joi", 15)}
    assert inceputuri_atinse({("Joi", 8)}, ORE, 2) == {("Joi", 8)}
    assert inceputuri_atinse({("Joi", 20)}, ORE, 2) == {("Joi", 19)}
