"""Generatorul: verificatorul pe orare construite de mână, modelul CP-SAT pe instanțe mici (optimul
lui coincide cu costul verificatorului), diagnosticul pe instanțe imposibile, euristica."""
from __future__ import annotations

from ortools.sat.python import cp_model

from app.generator.conflicte import diagnosticheaza
from app.generator.constructiv import construieste
from app.generator.instanta import (
    TOATE_SAPTAMANILE, Act, Atom, Config, Instanta, Pachet, Plasare, Prof, SalaG,
)
from app.generator.model import ModelOrar
from app.generator.preverificari import preverifica
from app.generator.rezolva import BlocareP, genereaza
from app.generator.verificare import evalueaza

TOT = frozenset(TOATE_SAPTAMANILE)


def act(i: int, *, atomi=(), prof=None, durata=2, tip="seminar", materie=None, pachet=None, bisapt=False,
        categorie="seminar", id_materie=None, masca=TOT) -> Act:
    return Act(
        id=i, materie=materie or f"M{i}", tip=tip, durata=durata, bisapt=bisapt, masca=frozenset(masca),
        atomi=frozenset(atomi), pachet=pachet, curs="curs" in tip, profesor=prof, categorie=categorie,
        sala_fixa=None, studenti=None, eticheta="g", id_materie=id_materie,
    )


def instanta(acts, *, atomi=(1, 2), profi=(10, 11), sali=None, pachete=(), cfg=None, indisponibil=None) -> Instanta:
    sali = sali or [SalaG(100, "S.1", "seminar", None, None), SalaG(101, "S.2", "seminar", None, None),
                    SalaG(102, "Amf", "amfiteatru", None, None)]
    return Instanta(
        acts={a.id: a for a in acts},
        sali={s.id: s for s in sali},
        atomi={a: Atom(a, f"G{a}", 20) for a in atomi},
        profesori={p: Prof(p, f"P{p}", indisponibil=frozenset((indisponibil or {}).get(p, ()))) for p in profi},
        pachete={p.id: p for p in pachete},
        config=cfg or Config(),
    )


# ---------------------------------------------------------------- verificatorul


def test_suprapunere_la_studenti_si_profesori():
    inst = instanta([act(1, atomi=[1], prof=10), act(2, atomi=[1], prof=10)])
    ev = evalueaza(inst, {1: Plasare(0, 8, None, 100), 2: Plasare(0, 8, None, 101)})
    feluri = {i.fel for i in ev.incalcari}
    assert {"studenti", "profesori"} <= feluri


def test_saptamani_alternante_nu_se_ciocnesc():
    inst = instanta([act(1, atomi=[1], bisapt=True), act(2, atomi=[1], bisapt=True)])
    ev = evalueaza(inst, {1: Plasare(0, 8, "SI", 100), 2: Plasare(0, 8, "SP", 101)})
    assert ev.valida, ev.incalcari
    ev = evalueaza(inst, {1: Plasare(0, 8, "SI", 100), 2: Plasare(0, 8, "SI", 101)})
    assert any(i.fel == "studenti" for i in ev.incalcari)


def test_sapt_1_7_si_8_14_pot_imparti_slotul():
    inst = instanta([act(1, atomi=[1], masca=range(1, 8)), act(2, atomi=[1], masca=range(8, 15))])
    ev = evalueaza(inst, {1: Plasare(0, 8, None, 100), 2: Plasare(0, 8, None, 101)})
    assert ev.valida, ev.incalcari


def test_cursurile_unui_pachet_cu_o_alegere_stau_in_paralel():
    pach = Pachet(50, "Opționale", frozenset({1, 2}), alegeri=1)
    acts = [act(1, pachet=50, tip="curs", prof=10), act(2, pachet=50, tip="curs", prof=11), act(3, atomi=[1])]
    inst = instanta(acts, pachete=[pach])
    paralel = {1: Plasare(0, 8, None, 100), 2: Plasare(0, 8, None, 101), 3: Plasare(0, 10, None, 100)}
    assert evalueaza(inst, paralel).valida
    # cursul de pachet nu are voie peste o oră obligatorie a țintei
    peste = {**paralel, 3: Plasare(0, 8, None, 102)}
    assert any(i.fel == "studenti" for i in evalueaza(inst, peste).incalcari)
    # cu două alegeri, cursurile nu mai pot sta în paralel
    inst2 = instanta(acts, pachete=[Pachet(50, "Opționale", frozenset({1, 2}), alegeri=2)])
    assert any(i.fel in ("studenti", "pachet") for i in evalueaza(inst2, paralel).incalcari)


def test_acces_la_optional_cere_o_instanta_libera():
    pach = Pachet(50, "Opționale", frozenset({1, 2}))
    acts = [
        act(1, atomi=[1]), act(2, atomi=[2]),
        act(3, pachet=50, materie="Opt", id_materie=7), act(4, pachet=50, materie="Opt", id_materie=7),
    ]
    inst = instanta(acts, pachete=[pach])
    # instanța 3 e peste ora lui G1, instanța 4 peste ora lui G2: fiecare are totuși una liberă
    ok = {1: Plasare(0, 8, None, 100), 2: Plasare(0, 10, None, 100), 3: Plasare(0, 8, None, 101), 4: Plasare(0, 10, None, 101)}
    assert evalueaza(inst, ok).valida
    rau = {**ok, 4: Plasare(0, 8, None, 102)}
    assert any(i.fel == "acces_optionale" for i in evalueaza(inst, rau).incalcari)


def test_limite_zilnice_si_disponibilitate():
    cfg = Config(max_ore_zi=4, max_ore_legate=3)
    acts = [act(1, atomi=[1], prof=10), act(2, atomi=[1], prof=11), act(3, atomi=[1])]
    inst = instanta(acts, cfg=cfg, indisponibil={10: [(0, 8)]})
    ev = evalueaza(inst, {1: Plasare(0, 8, None, 100), 2: Plasare(0, 10, None, 100), 3: Plasare(0, 12, None, 100)})
    feluri = {i.fel for i in ev.incalcari}
    assert {"ore_zi", "ore_legate", "disponibilitate"} <= feluri


def test_costul_ferestrelor_si_al_zilei_libere():
    acts = [act(1, atomi=[1]), act(2, atomi=[1])]
    inst = instanta(acts, atomi=(1,))
    w = inst.config.w
    coef = inst.atomi[1].coef
    ev = evalueaza(inst, {1: Plasare(1, 8, None, 100), 2: Plasare(1, 12, None, 100)})
    # 2 ore de fereastră pe fiecare paritate
    assert ev.termeni["ferestre"] == w("ferestre") * coef * 4
    assert ev.termeni["zi_libera"] == 0  # luni și vineri sunt libere
    ev = evalueaza(inst, {1: Plasare(0, 8, None, 100), 2: Plasare(0, 10, None, 100)})
    assert ev.termeni["ferestre"] == 0


# ---------------------------------------------------------------- modelul


def _rezolva(model: ModelOrar, timp: float = 20):
    model.obiectiv()
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = timp
    s.parameters.num_workers = 4
    st = s.Solve(model.m)
    return st, s


def _instanta_mica() -> Instanta:
    pach = Pachet(50, "Opționale", frozenset({1, 2}))
    acts = [
        act(1, atomi=[1, 2], prof=10, tip="curs", categorie="amfiteatru", id_materie=1),
        act(2, atomi=[1], prof=11, id_materie=1),
        act(3, atomi=[2], prof=11, id_materie=1),
        act(4, atomi=[1], prof=10, bisapt=True),
        act(5, atomi=[2], prof=10, bisapt=True),
        act(6, pachet=50, tip="curs", prof=11, categorie="amfiteatru"),
        act(7, pachet=50, materie="Opt", id_materie=9, prof=10),
        act(8, pachet=50, materie="Opt", id_materie=9, prof=11),
    ]
    return instanta(acts, pachete=[pach], cfg=Config(max_ore_zi=6, max_ore_legate=4))


def test_modelul_gaseste_optimul_iar_costul_coincide_cu_verificatorul():
    inst = _instanta_mica()
    model = ModelOrar(inst, cu_sali=True)
    st, s = _rezolva(model, 60)
    assert st == cp_model.OPTIMAL
    plasari = model.plasari(s.BooleanValue)
    ev = evalueaza(inst, plasari)
    assert ev.valida, ev.incalcari
    assert int(s.ObjectiveValue()) == ev.cost
    termeni = model.valori_termeni(s.Value)
    assert {k: v for k, v in termeni.items() if v} == {k: v for k, v in ev.termeni.items() if v}


def test_fixarea_si_stabilitatea():
    inst = _instanta_mica()
    model = ModelOrar(inst, cu_sali=True)
    _st, s = _rezolva(model)
    baza = model.plasari(s.BooleanValue)
    # re-optimizare cu o activitate fixată altundeva: celelalte rămân valide
    fixe = {1: Plasare(2, 14, None)}
    m2 = ModelOrar(inst, fixe=fixe, cu_sali=True, referinta=baza)
    st, s2 = _rezolva(m2)
    assert st in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    nou = m2.plasari(s2.BooleanValue)
    assert nou[1].timp() == (2, 14, None)
    assert evalueaza(inst, nou, referinta=baza).valida


def test_diagnosticul_gaseste_disponibilitatea():
    # profesorul 10 e disponibil doar luni 8-10, dar are două activități de câte 2 ore
    tot = {(d, h) for d in range(5) for h in range(8, 20)} - {(0, 8), (0, 9)}
    inst = instanta([act(1, atomi=[1], prof=10), act(2, atomi=[2], prof=10)], indisponibil={10: tot})
    # preverificările îl prind deja
    assert any(c.nivel == "eroare" and c.fel == "disponibilitate" for c in preverifica(inst))
    conf = diagnosticheaza(inst, timp=20, fire=2)
    assert [e["familie"] for e in conf["nucleu"]] == ["disponibilitate"]
    assert conf["minim"]


def test_diagnosticul_gaseste_blocari_incompatibile():
    inst = instanta([act(1, atomi=[1], prof=10), act(2, atomi=[1], prof=11)])
    blocari = {1: Plasare(0, 8, None), 2: Plasare(0, 8, None)}
    conf = diagnosticheaza(inst, blocari_timp=blocari, timp=20, fire=2)
    assert {e["familie"] for e in conf["nucleu"]} == {"blocari"}
    assert len(conf["nucleu"]) == 2


def test_euristica_si_generarea_cap_coada():
    inst = _instanta_mica()
    _sol, neplasate = construieste(inst)
    assert not neplasate
    rez = genereaza(inst, timp=15, fire=2)
    assert rez.stare == "ok", rez.mesaj
    assert rez.evaluare is not None and rez.evaluare.valida
    assert evalueaza(inst, rez.plasari).valida


def test_generarea_cu_blocari_si_vecinatate():
    inst = _instanta_mica()
    rez = genereaza(inst, timp=10, fire=2)
    baza = rez.plasari
    blocari = {2: BlocareP(timp=True, sala=False)}
    rez2 = genereaza(
        inst, timp=10, fire=2, baza=baza, blocari=blocari, vecinatate={3, 4, 5}, referinta=baza,
        porneste_din_baza=True,
    )
    assert rez2.stare == "ok", rez2.mesaj
    for a in (1, 2, 6, 7, 8):
        assert rez2.plasari[a].timp() == baza[a].timp()
