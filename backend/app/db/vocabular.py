"""Vocabularul fix al domeniului. Singura sursă pentru valorile permise: modelele (CHECK-uri),
importul și API-ul le iau de aici. Nu inventa alte valori."""
from __future__ import annotations

ZILE = ("Luni", "Marti", "Miercuri", "Joi", "Vineri", "Sambata", "Duminica")

#: Nivelurile unei unități de învățământ (GRUPA.TIP).
NIVELURI = ("specializare", "serie", "grupa", "semigrupa", "optional")

TIPURI_SALA = ("fizica", "externa", "virtuala")

ROLURI = ("student", "voluntar", "profesor", "admin")

#: Felurile de perioade din structura anului, în ordinea de afișare, cu eticheta lor.
FELURI_PERIOADA = {
    "didactica": "Activitate didactică",
    "vacanta": "Vacanță",
    "sesiune": "Sesiune",
    "restante": "Sesiune de restanțe și măriri",
    "licenta": "Licență / disertație",
    "liber": "Zi liberă",
}

#: Pentru cine e o perioadă din structura anului.
PENTRU = {
    "toti": "toți anii",
    "neterminali": "anii neterminali",
    "terminali": "anii terminali",
}

#: SI = săptămâni impare, SP = săptămâni pare; NULL = în fiecare săptămână.
FRECVENTE = ("SI", "SP")

SEMIGRUPE = ("Gr_1", "Gr_2", "Gr_3", "Gr_4")

#: Cheile de permisiune. În v0 se folosesc efectiv incarcare, structura, utilizatori,
#: orar_profesori; celelalte rămân definite pentru secțiunile viitoare.
CHEI_PERMISIUNE = (
    "incarcare",
    "review",
    "editare",
    "orar_profesori",
    "sesizari",
    "evenimente",
    "statistici",
    "structura",
    "tutoriate",
    "utilizatori",
    "interfata",
)

FELURI_SURSA = ("csv", "web")

#: Starea unei citiri din site-ul FMI (CITIRE_WEB).
STARI_CITIRE = ("asteapta", "ruleaza", "gata", "esuat")
#: Felul unui rând citit: activitate din orarul grupelor sau ședință de tutoriat.
FELURI_RAND = ("orar", "tutoriat")
#: Câmpurile unui rând citit din care învață memoria corecturilor (CORECTURA_OCR). Ziua și
#: orele nu: țin de poziția celulei în tabel, nu de textul citit.
CAMPURI_INVATATE = ("formatiune", "materie", "profesor", "sala", "tip", "frecventa", "saptamani", "semigrupa", "sectiune")

#: Numerotarea academică are cel mult atâtea săptămâni pe semestru.
SAPTAMANI_PE_SEMESTRU = 14

# --- generatorul de orare ---

#: Categoria unei săli, din punctul de vedere al generatorului. „extern” = online sau în afara
#: facultății: nu intră în constrângerile de săli.
CATEGORII_SALA = {
    "amfiteatru": "Amfiteatru",
    "seminar": "Sală de seminar",
    "laborator": "Laborator de calculatoare",
    "laborator_specializat": "Laborator specializat",
    "extern": "Extern / online",
}

#: Felul unui cadru didactic: asociații au ponderea mai mare la compactarea zilelor.
FELURI_PROFESOR = ("titular", "asociat")

#: săptămânal; bisaptamanal = o dată la două săptămâni, paritatea o alege generatorul.
TIPARE = ("saptamanal", "bisaptamanal")

#: Disponibilitatea unei ore pentru un profesor; ora fără rând = disponibilă.
STARI_DISPONIBILITATE = ("indisponibil", "preferat")

STARI_RULARE = ("in_asteptare", "ruleaza", "terminata", "esuata", "anulata")
FELURI_RULARE = ("generare", "reoptimizare", "diagnostic")
SURSE_VARIANTA = ("generator", "orar_actual", "manual")

#: Grila generatorului: zilele lucrătoare și orele 8-20.
ZILE_GENERATOR = ZILE[:5]
ORA_MIN, ORA_MAX = 8, 20

# --- campanii: planul de învățământ al unei perioade ---

#: Felul unei componente din plan (TIP-ul activităților rezultate).
TIPURI_PLAN = ("curs", "seminar", "laborator", "proiect")

#: Pe ce formațiuni se desface o linie din plan: formațiunea însăși (cursul seriei), fiecare
#: grupă de sub ea sau fiecare semigrupă.
NIVELURI_PLAN = ("formatiune", "grupa", "semigrupa")

#: De unde vine disponibilitatea unui profesor într-o perioadă.
SURSE_DISPONIBILITATE = ("admin", "csv", "copiat", "profesor")

# --- Calendarul ASMI și rezervările de săli ---

#: Categoria unui eveniment din calendar (decide culoarea în pagină).
CATEGORII_EVENIMENT = {
    "activitate": "Activitate",
    "termen": "Termen",
    "inscriere": "Înscriere",
    "altul": "Altul",
}

#: Cine vede un eveniment privat. VALOARE: „licenta:1” / „master:2” pentru `an`, codul specializării
#: (CTI, INFO, …) pentru `spec`, numele rolului Keycloak pentru `rol`, gol pentru `conectati`,
#: `studenti` și `terminal`. `studenti`, `an`, `terminal` și `spec` formează împreună publicul
#: „studenți”: anii între ei cu SAU, specializările între ele cu SAU, iar anii cu specializările cu ȘI.
TIPURI_PUBLIC = ("conectati", "studenti", "an", "terminal", "spec", "rol")

#: Unde se ține un eveniment: o sală a facultății (o rezervă), online, sau în altă parte.
TIPURI_LOC = {"sala": "Sală a facultății", "online": "Online", "extern": "Altă locație"}

#: Rolurile Keycloak propuse în formular, cu eticheta lor; adminul poate scrie și altele.
ROLURI_CALENDAR = {
    #: dat de SSO oricărui email @asmi.ro verificat
    "voluntar": "Voluntari ASMI",
    "asmi-member": "Membri ASMI",
    #: rol de realm din SSO („Utilizator de CDDD”)
    "cddd": "CDDD",
    "decanat": "Decanat",
}

# --- Sesizările vizitatorilor ---

#: Starea unei sesizări: noua = netratată; rezolvata / respinsa = tratată de cineva.
STARI_SESIZARE = ("noua", "rezolvata", "respinsa")

# --- „Customizează interfața” ---

#: Unde se aplică o temă: fundalul paginilor sau banda animată de deasupra footerului.
ZONE_TEMA = ("fundal", "footer")
#: Ce arată: un desen din aplicație sau o imagine încărcată (FISIER_INTERFATA).
SURSE_TEMA = ("predefinit", "imagine")
#: Desenele pixel art din frontend (frontend/src/components/tema/predefinite.tsx).
TEME_PREDEFINITE = ("sanie", "dubita", "zapada", "valuri", "stele", "frunze", "petale", "licurici")
#: model = repetat ca un tapet; traverseaza = trece dintr-o parte în alta; balans = se leagănă pe loc.
MISCARI_TEMA = ("model", "traverseaza", "balans", "static")
DIRECTII_TEMA = ("stanga", "dreapta")
#: Imaginile încărcate: doar formate raster (SVG poate purta script).
TIPURI_IMAGINE = ("image/png", "image/gif", "image/webp")

# --- Tutoriatele ASMI: campania pe semestru ---

#: Stările unei campanii de tutoriate, în ordinea firească (app/domain/tutoriate.py::tranzitie).
STARI_CAMPANIE_TUTORIATE = ("draft", "recrutare_deschisa", "selectie_si_planificare", "activ", "sesiune_incheiata")
#: Tipul unei întrebări din formularul de înscriere: text liber, o alegere, mai multe alegeri.
TIPURI_INTREBARE = ("text", "single", "multi")
#: Starea unei aplicații de tutore; `asteptare` = lista de așteptare.
STARI_APLICATIE = ("in_asteptare", "acceptat", "asteptare", "respins")
#: Starea derogării cerute pentru o materie neeligibilă.
STARI_DEROGARE = ("ceruta", "aprobata", "respinsa")
#: Decizia responsabililor pe o materie a aplicației (NULL = urmează starea aplicației).
DECIZII_MATERIE = ("acceptat", "respins")
#: Disponibilitatea unui aplicant pe un slot; slotul fără rând = disponibil.
STARI_DISPONIBILITATE_TUTOR = ("nu_pot", "nu_prefer")
#: O ședință anulată sau mutată punctual.
FELURI_EXCEPTIE_TUTORIAT = ("anulat", "mutat")
#: Grila tutoriatelor, de luni până vineri, între ORA_MIN și ORA_MAX_TUTORIAT: disponibilitatea
#: tutorilor e din oră în oră (8–9 … 20–21), iar un tutoriat ține 2 ore și poate începe la orice
#: oră (8–10 … 19–21), ca să încapă și între materiile cu un număr impar de ore.
ORA_MAX_TUTORIAT = 21
DURATA_SLOT_TUTORIAT = 2
ORE_DISPONIBILITATE = tuple(range(ORA_MIN, ORA_MAX_TUTORIAT))
SLOTURI_TUTORIAT = tuple(range(ORA_MIN, ORA_MAX_TUTORIAT - DURATA_SLOT_TUTORIAT + 1))
#: Sala de care are nevoie un tutoriat (o cere tutorele, pe fiecare materie).
TIPURI_SALA_TUTORIAT = ("seminar", "laborator")
#: Sala cerută în aplicație, pe materie: și „oricare” (Nu contează, #59), care nu cere laborator.
TIPURI_SALA_APLICATIE = (*TIPURI_SALA_TUTORIAT, "oricare")
#: Anii de studiu care au tutoriate: 1 și 2, iar la CTI (patru ani de licență) 1, 2 și 3.
ANI_CU_TUTORIATE = (1, 2)
ANI_CU_TUTORIATE_SPECIALIZARE = {"CTI": (1, 2, 3)}
#: Specializările ale căror tutoriate se țin împreună cu alta: INFO-EN merge la tutoriatele de
#: la INFO (aceeași materie, sub numele în română), iar studenții lor sunt grupe țintă ale lor.
SPECIALIZARI_COMUNE = {"INFO-EN": "INFO"}
#: Numele în română ale materiilor de la INFO-EN, când diferă (cele identice se potrivesc singure).
MATERII_IN_ROMANA = {
    "AlgorithmProgr": "ProgAlgo",
    "CompSystArchit": "ArhSistCalcul",
    "Tools&TechnInCS": "Instr&TehBazaInfo",
    "WebTechniques": "Tehnici web",
}
#: Cine e întrebat în formular dacă ar ține tutoriatul și în engleză (specializarea și anii);
#: „da” cere un certificat de limbă engleză de nivel cel puțin B2.
INTREBATI_DE_ENGLEZA = ("INFO", (2, 3))
#: Câte tutoriate are o materie pe semestru, după specializare (Informatică, cu INFO-EN la comun:
#: două); restul (MATE, CTI, MATE-INFO, …) au unul.
MAX_TUTORIATE_SPECIALIZARE = {"INFO": 2}
MAX_TUTORIATE_IMPLICIT = 1
#: Câți tutori țin cel mult același tutoriat și cu câți prieteni poate cere un tutore să-l țină.
MAX_TUTORI_PE_TUTORIAT = 3
MAX_PRIETENI_TUTOR = 2
#: Orele de practică de licență, pe specializare: (maximul admis, anii în care se aplică). În
#: formular, „de câte mai ai nevoie” e între 0 și maximul specializării (INFO-EN ca INFO).
ORE_PRACTICA_MAXIME = {
    "MATE": (125, (2, 3)), "MATE-APL": (125, (2, 3)), "MATE-INFO": (125, (2, 3)),
    "INFO": (160, (2, 3)),
    "CTI": (180, (2, 3, 4)),
}
#: Maximul când specializarea sau anul nu au o valoare anume (cel mai mare dintre ele).
ORE_PRACTICA_MAX_GENERAL = max(ore for ore, _ani in ORE_PRACTICA_MAXIME.values())
#: Domeniul emailului instituțional al studenților (opțional în formularul tutorilor).
DOMENIU_EMAIL_STUDENT = "s.unibuc.ro"
