# Plan: paritatea cu orarul vechi

Comparație între `Orarul-Salilor` (vechi: FastAPI + Jinja/HTMX, SQLite) și `orarul-salilor-nou`
(FastAPI + React, PostgreSQL). Scopul: orarul nou să aibă tot ce avea cel vechi.

## Ce există deja în ambele

Orarul pe grupă / sală / profesor, săli libere, căutare, personalizarea opționalelor (în
browser), „Orarul meu” (grupa și semigrupa în cont), SSO Keycloak, structura anului și
săptămânile, încărcarea orarului (CSV + citire de pe site cu OCR și coadă de verificare),
versiunile orarului (istoric, diferențe, restaurare, perioada implicită), blocarea sălilor,
calendarul ASMI (evenimente publice), rezervări de săli, articolul ASMI din subsol.

## Doar în orarul nou

Generatorul de orare (CP-SAT), campaniile de generare, disponibilitatea profesorilor,
schema bazei de date, coprofesori, rezervări de săli cu vizibilitate.

## Ce lipsește din orarul nou

Pașii de mai jos. Fiecare indică sursa din orarul vechi (`Orarul-Salilor/src/orar/...`).

### Step 1. Sesizări: „Raportează o problemă” și tratarea lor

Vizitatorii trimit o sesizare de sub orice orar; adminii cu permisiunea `sesizari` o tratează
din panou. Vechi: `web/routers/sesizari.py`, tabela `SESIZARE`, `_raporteaza.html`,
`admin_sesizari.html`.

### Step 2. Editarea manuală a orarului, cu corecții reaplicate la încărcare

Admin cu permisiunea `editare` adaugă sau schimbă o activitate (materie, zi, ore, profesori,
sală, ținte). Fiecare schimbare se ține ca o corecție și se reaplică după fiecare încărcare
sau restaurare de versiune; corecțiile care nu își mai găsesc activitatea apar ca neaplicate.
Vechi: `web/routers/editare.py`, `db/corectii.py`, tabela `CORECTIE`, `admin_corectii.html`.

### Step 3. Utilizatori, roluri și permisiuni în panou

Pagina „Utilizatori” e acum doar un schelet. Trebuie: lista conturilor, rolul local (student,
voluntar, profesor, admin), permisiunile acordate peste cele din SSO (tabela `PERMISIUNE`
există deja), cererea de rol de profesor din cont și aprobarea ei, și protejarea rutelor
pe permisiune (`cere_permisiune`), nu doar pe admin. Vechi: `web/routers/admin.py`
(`/utilizatori/...`), `web/deps.py`, `web/sso.py` (`ROLURI_CLIENT`, `ROLURI_REALM_PERMISIUNI`).

### Step 4. „Orarul meu”: alegerile în cont și orarul profesorului

Opționalele, facultativele, limbile și tutoriatele alese se salvează acum doar în
localStorage; în vechi se salvau în cont (`ASCUNSE`, `TUTORIATE_ALESE`, coloanele există deja
în `USER`) și se vedeau pe orice dispozitiv. Un profesor aprobat vede în „Orarul meu” propriul
orar de profesor. Vechi: `web/routers/cont.py`, `web/routers/personal.py`, `web/afisare.py`.

### Step 5. Evenimente personale și activități importate în „Orarul meu”

Utilizatorul își adaugă evenimente proprii (săptămânale sau cu dată) și importă activități
în orarul personal. Vechi: tabelele `EVENIMENT_PERSONAL`, `ACTIVITATE_IMPORTATA`,
`web/routers/personal.py`, `_personal_evenimente.html`, `_personal_import*.html`.

### Step 6. Abonament la calendar (ICS) și export CSV public

Link de abonament `.ics` cu token (creare, revocare, pagină de ajutor) pentru orarul ales,
plus exportul CSV al orarului unei perioade și butonul „Exportă” de pe orar. Vechi:
`web/ics.py`, `web/abonamente.py`, `web/routers/abonamente.py`, `web/export.py`,
`db/export_csv.py`, tabela `ABONAMENT_CALENDAR`, `_exporta.html`.

### Step 7. „Orarul în cifre” și filtrele salvate

Statistici pe intervale: câți oameni au ore, câți sunt liberi, gradul de ocupare al sălilor,
cu mărimi presupuse ale grupelor (15/semigrupă, 30/grupă, editabile) și filtre salvate cu
nume. Permisiunea `statistici`. Vechi: `db/statistici.py`, `web/routers/statistici.py`,
tabela `FILTRU_SALVAT`, `admin_statistici.html`, `static/js/statistici.js`.

### Step 8. Tutoriate: pagina publică, alegerea lor și contul de tutor

`/tutoriate` pe specializări și ani, bifarea lor ca să apară în orarul grupei (categorie
separată, dropdown „Tutoriate”), iar tutorele își vede tutoriatele marcate „ții tu”, le
schimbă linkurile și descrierea și anulează o ședință. Vechi: `web/routers/tutoriate.py`,
`db/tutoriate.py`, `domain/tutoriate.py`, tabelele `TUTORIAT`, `TUTOR`, `TUTORIAT_TUTOR`,
`TUTORIAT_ANULARE`.

### Step 9. Panoul responsabilului de tutoriate

Pentru rolul `responsabil-tutoriate`: intervalele cu cel mai mare procent de public liber și
sală liberă, crearea / duplicarea / ștergerea tutoriatelor, ședințe care sar peste vacanțe și
zile libere, asignarea tutorilor pe 6 luni (prelungire, retragere, invitație pe email), săli
din afara orarului, import și export CSV al foii de tutoriate. Vechi: `/tutoriate/panou/*`,
`domain/tutoriate_scheduler.py`, `ingest/tutoriate.py`.

### Step 10. Campaniile de tutoriate

Campanii cu formular configurabil, posturi deschise, aplicații (cu stări), echipe și sesiuni
propuse care se confirmă sau se resping. Vechi: `web/routers/tutoriate_campanie.py`,
`db/tutoriate_campanie.py`, tabelele `CAMPANIE_TUTORIATE`, `APLICATIE_TUTOR`,
`ECHIPA_TUTORIAT*`, `POSTURI_DESCHISE`, `SESIUNE_TUTORIAT`, `STRUCTURA_FORMULAR`.

### Step 11. Calendarul ASMI: câmpurile și afișarea din orarul vechi

Evenimentul nou nu are link, culoare, anii de studiu vizați, sala din nomenclator și felul
(ASMI / altă activitate). În vechi, un eveniment apărea pe orarul grupelor vizate doar în
săptămâna lui, cu rânduri de sâmbătă și duminică când era cazul, iar la creare se arătau
sălile libere de la cea mai încăpătoare. Vechi: `db/evenimente.py`,
`web/routers/evenimente.py`, `admin_eveniment.html`.

### Step 12. Panoul public „Orare”, bannerul de versiune și alerta de an nou

Vizitatorul trece la alt semestru sau la o versiune mai veche a orarului din panoul „Orare”
(acum versiunile se văd doar în admin), cu un banner când nu e orarul în vigoare. Adminii
văd, de la 30 septembrie, o alertă până configurează anul nou. Vechi: `_versiuni.html`,
`_banner_versiune.html`, `_alerta_an.html`, `db/versiuni.py`.

### Step 13. Sincronizarea automată cu site-ul FMI

Vechiul `sincronizeaza` (comandă + verificare zilnică) reîncărca orarul când data publicată pe
site era mai nouă. Noul README spune explicit că nimic nu rulează automat. Trebuie ales dacă
se readuce (verificare zilnică care doar anunță, sau care și pornește citirea) și cum se
potrivește cu serviciul `cititor`. Vechi: `worker/sync.py`, `worker/scheduler.py`,
`ingest/watcher.py`.

Out of scope: reîncărcarea fără confirmarea unui admin.

### Step 14. SSO: logout pe backchannel, roluri recitite, admin de urgență, conturi vechi

Logout-ul din alt site ASMI scoate și din Orar (backchannel), rolurile se recitesc la 5
minute, adminul de urgență intră pe `/login?admin=1` din variabilele de mediu, iar un cont
vechi se leagă de contul ASMI după email la prima intrare și își păstrează grupa și alegerile.
Vechi: `web/sso.py`, `web/auth.py`.

### Step 15. Paginile de confidențialitate, cookies și date personale, plus tipărirea

Paginile legale (`confidentialitate.html`, `cookies.html`, `date_personale.html`, cu exportul
și ștergerea datelor contului) și stilul de tipărire al orarului (`static/css/print.css`).

### Step 16. Verificarea finală a parității

Review peste tot ce s-a adăugat, comparat cu lista de mai sus și cu testele vechi
(`Orarul-Salilor/tests/`).

## De verificat separat

- Creditele și forma de evaluare (planurile de învățământ): noul are câmpurile în
  `nomenclatoare.py` și în importul CSV, dar nu și descărcarea planurilor (`orar planuri`).
- Capacitățile sălilor: noul le completează din generator, nu din `orar capacitati`.
- Comenzile CLI vechi (`surse`, `stats`, `evalueaza`, `reset`) nu au echivalent.
