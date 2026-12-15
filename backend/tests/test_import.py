from sqlalchemy import func, select

from app.db.models import Grupa, Ora, OraGrupa, Perioada, SursaOrar
from app.importuri.aplica import ImportRefuzat, aplica
from app.importuri.csv_orar import construieste_plan

CSV = """formatiune,zi,ore,profesor,materie,tip,frecventa,saptamani,semigrupa,sala,tinte
INFO Grupa 141,Luni,10-12,Stamate D,Geom&AlgLin,curs,,,,Amf.501,
INFO Grupa 142,Luni,10-12,Stamate D,Geom&AlgLin,curs,,,,Amf.501,
INFO Grupa 141,Marti,18-20,Stan F,BD,Lab,SI,sapt 1-7,Gr_1,L-410,
INFO Grupa 142,Marti,18-20,Stan F,BD,Lab,SP,,Gr_2,L.410,
INFO Grupa 141,Joi,8-10,Popa A,StructDate,seminar,,,,S-214,
INFO Master 410 (SAL - Security and Applied Logic),Vineri,16-18,Ionescu V,CryptoApl,curs,,,,ONLINE,
Optionale an I - INFO,Miercuri,14-16,Popescu M,ProgFunc,curs,,,,Amf.503,
Conferinte si Seminarii,Joi,18-20,,Conferinta,curs,,s23,,,
"""


def numar(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_plan_unifica_si_alege_proprietarul():
    plan = construieste_plan(CSV)
    assert plan.valid, plan.erori
    assert len(plan.randuri) == 8
    assert len(plan.activitati) == 7  # cursul de luni e o singură activitate
    curs = next(a for a in plan.activitati if a.rand.materie == "Geom&AlgLin")
    assert curs.proprietar == ("serie", "INFO", "14") and curs.legaturi == []
    lab = next(a for a in plan.activitati if a.rand.semigrupa == "Gr_1")
    assert lab.proprietar == ("grupa", "INFO", "141", "Gr_1")
    opt = next(a for a in plan.activitati if a.rand.materie == "ProgFunc")
    assert opt.proprietar == ("optional", "Optionale an I - INFO")
    assert opt.legaturi == [("serie", "INFO", "14")]
    mesaje = " ".join(p.mesaj for p in plan.avertismente)
    assert "„s23” nu e un interval" in mesaje
    assert "pachetul „Conferinte si Seminarii” nu are ținte" in mesaje


def test_erori_pe_linie_si_aplicare_refuzata(db):
    plan = construieste_plan(
        "formatiune,zi,ore,materie,frecventa\nINFO Grupa 141,Lunes,10-12,BD,\nINFO Grupa 141,Luni,12-10,BD,XX\n"
    )
    assert {(p.linie, p.coloana) for p in plan.erori} == {(2, "zi"), (3, "ore"), (3, "frecventa")}
    try:
        aplica(db, plan, "2026-2027", 1, "x.csv", "0" * 64)
        raise AssertionError("trebuia refuzat")
    except ImportRefuzat:
        pass


def test_aplica_si_reimportul_inlocuieste(db):
    r = aplica(db, construieste_plan(CSV), "2026-2027", 1, "orar.csv", "a" * 64)
    db.commit()
    assert r.ore_inserate == 7 and r.ore_sterse == 0
    assert numar(db, Ora) == 7
    assert numar(db, OraGrupa) == 1
    tipuri = dict(db.execute(select(Grupa.tip, func.count()).group_by(Grupa.tip)).all())
    assert tipuri == {"specializare": 1, "serie": 1, "grupa": 3, "semigrupa": 2, "optional": 2}
    g141 = db.scalar(select(Grupa).where(Grupa.nume == "Grupa 141"))
    assert g141.slug == "grupa-141" and g141.an_studiu == 1 and g141.specializare == "INFO"
    sg = db.scalar(select(Grupa).where(Grupa.tip == "semigrupa", Grupa.parinte == g141.id_grupa))
    assert sg.nume == "Grupa 141 Gr_1"
    lab = db.scalar(select(Ora).where(Ora.semigrupa == "Gr_1"))
    assert lab.id_grupa == sg.id_grupa and lab.frecventa == "SI" and lab.saptamani == "sapt 1-7"

    # reimport fără grupa 142 și fără master: înlocuiește, nu dublează, curăță nodurile orfane
    mai_mic = "\n".join(l for l in CSV.splitlines() if "142" not in l and "Master" not in l) + "\n"
    r2 = aplica(db, construieste_plan(mai_mic), "2026-2027", 1, "orar2.csv", "b" * 64)
    db.commit()
    assert r2.ore_sterse == 7
    assert numar(db, Ora) == 5  # 141: curs, laborator, seminar + opționalul + conferința
    assert db.scalar(select(Grupa).where(Grupa.nume == "Grupa 142")) is None
    assert db.scalar(select(Grupa).where(Grupa.nume.like("Master%"))) is None
    # cursul îl are acum doar grupa 141, care e singură în serie → seria rămâne proprietar
    assert numar(db, Perioada) == 1
    assert db.scalar(select(SursaOrar.url)).startswith("orar2.csv")


def test_semestrul_2_refoloseste_arborele_anului(db):
    aplica(db, construieste_plan(CSV), "2026-2027", 1, "s1.csv", "a" * 64)
    aplica(db, construieste_plan(CSV), "2026-2027", 2, "s2.csv", "b" * 64)
    db.commit()
    assert numar(db, Ora) == 14
    assert db.scalar(select(func.count()).select_from(Grupa).where(Grupa.nume == "Grupa 141")) == 1


def test_grupa_cu_toate_orele_la_serie_ramane_in_arbore(db):
    csv = (
        "formatiune,zi,ore,materie\n"
        "INFO Grupa 141,Luni,8-10,BD\nINFO Grupa 142,Luni,8-10,BD\nINFO Grupa 142,Marti,8-10,SO\n"
    )
    r = aplica(db, construieste_plan(csv), "2026-2027", 1, "x.csv", "a" * 64)
    assert r.noduri_sterse == 0
    assert db.scalar(select(Grupa).where(Grupa.nume == "Grupa 141")) is not None
    r = aplica(db, construieste_plan(csv), "2026-2027", 1, "x.csv", "a" * 64)
    assert r.noduri_create == 0 and r.noduri_sterse == 0


def test_mai_multe_semigrupe_inseamna_toata_grupa():
    plan = construieste_plan("formatiune,zi,ore,materie,semigrupa\nINFO Grupa 141,Luni,8-10,BD,Gr_1/Gr_2\n")
    assert plan.valid and plan.randuri[0].semigrupa is None
    assert plan.avertismente[0].coloana == "semigrupa"


def test_fisierul_vechi_de_orar_ca_exemplu():
    """Forme reale de titluri de pe paginile FMI."""
    csv = (
        "formatiune;zi;ore;materie\n"
        "INFO Seriile 33,34,35: Optionale an III - INFO (Curs);Luni;8-10;ML\n"
        "INFO Grupa 331;Luni;10-12;SO\nINFO Grupa 341;Luni;10-12;SO\nINFO Grupa 351;Luni;12-14;SO\n"
    )
    plan = construieste_plan(csv)
    assert plan.valid
    pachet = plan.formatiuni["INFO Seriile 33,34,35: Optionale an III - INFO (Curs)"]
    assert sorted(t[2] for t in plan.tinte_pachete[pachet]) == ["33", "34", "35"]
