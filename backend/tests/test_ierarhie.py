import pytest

from app.domain.ierarhie import normalizeaza_semigrupa, parse_formatiune, tinte_din_titlu
from app.domain.sali import normalizeaza_sala
from app.domain.slug import slug_unic, slugify


def test_grupa_obisnuita():
    f = parse_formatiune("INFO Grupa 144")
    assert (f.fel, f.specializare, f.serie, f.grupa, f.an_studiu) == ("grupa", "INFO", "14", "144", 1)
    assert parse_formatiune("MATE APL. Grupa 221").specializare == "MATE-APL"
    assert parse_formatiune("MATE-INFO Grupa 211").specializare == "MATE-INFO"


def test_master_fara_serie():
    f = parse_formatiune("INFO Master 410 (SAL - Security and Applied Logic)")
    assert (f.fel, f.specializare, f.serie, f.grupa, f.an_studiu) == ("master", "INFO", None, "410", 1)
    assert f.detaliu == "SAL - Security and Applied Logic"
    assert parse_formatiune("MATE Master 502 (MD - Matematica didactica)").an_studiu == 2


@pytest.mark.parametrize(
    "titlu",
    ["Optionale an II - MATE-INFO", "Conferinte si Seminarii", "(studenti Fizica/Robotica, an 1, grupa 101ROB)"],
)
def test_restul_sunt_pachete(titlu):
    assert parse_formatiune(titlu).e_pachet


SPEC = {"INFO", "CTI", "MATE", "MATE-INFO", "MATE-APL"}


@pytest.mark.parametrize(
    ("titlu", "tinte"),
    [
        ("Optionale an II - MATE-INFO", ("MATE-INFO an 2",)),
        ("Optionale an II - MATE APLICATE (1)", ("MATE-APL an 2",)),
        (
            "Facultative an II (Mate, Mate-Info, Mate Apl., Info, CTI)",
            ("MATE-INFO an 2", "MATE-APL an 2", "MATE an 2", "INFO an 2", "CTI an 2"),
        ),
        ("INFO Seriile 33,34,35: Optionale an III - INFO (Curs)", ("seria 33", "seria 34", "seria 35")),
        ("Optionale an I Master INFO", ("INFO master an 1",)),
        ("Facultative an I (Mate, Info, CTI)", ("MATE an 1", "INFO an 1", "CTI an 1")),
        ("Conferinte si Seminarii", ()),
        ("(studenti Fizica/Robotica, an 1, grupa 101ROB)", ()),
    ],
)
def test_tinte_din_titlu(titlu, tinte):
    assert set(tinte_din_titlu(titlu, SPEC)) == set(tinte)


def test_semigrupa():
    assert normalizeaza_semigrupa("Gr_1") == "Gr_1"
    assert normalizeaza_semigrupa("gr 2") == "Gr_2"
    assert normalizeaza_semigrupa("") is None
    with pytest.raises(ValueError):
        normalizeaza_semigrupa("Gr_5")


def test_sali_si_slug():
    assert normalizeaza_sala("L-507").nume == "L.507"
    assert normalizeaza_sala("ONLINE").tip == "virtuala"
    assert normalizeaza_sala("IMAR (sala 306)").tip == "externa"
    assert normalizeaza_sala("") is None
    assert slugify("Geom&AlgLin Ștefan") == "geom-alglin-stefan"
    ocupate = {"grupa-144", "grupa-144-2"}
    assert slug_unic("Grupa 144", ocupate.__contains__) == "grupa-144-3"
