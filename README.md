# Orarul Sălilor

Orarul Facultății de Matematică și Informatică (Universitatea din București), făcut pentru
ASMI. Backend FastAPI + frontend React/Tailwind, temă dark „terminal meets modern”.

Acum: **prima pagină**, **SSO** (Keycloak ASMI, flux BFF), **baza de date** (PostgreSQL, Alembic)
și **panoul de admin** cu trei acțiuni: încărcarea orarului din CSV, structura anului universitar și
schema bazei de date. Se dezvoltă un feature la un moment dat.

## Pornire (totul în Docker)

```bash
docker compose up -d --build
```

- Frontend: http://localhost:5173
- Backend:  http://localhost:8347  (`/api/me`, `/auth/*`, `/healthz`)

Implicit rulează în **mod demo** (`ORAR_DEV_USER=1`): apasă „Conectează-te · Cont ASMI” ca să
vezi starea autentificată, fără Keycloak.

## Baza de date

PostgreSQL rulează în compose (serviciul `db`, volumul `orar-pg`). Migrările Alembic se aplică
singure la pornirea backendului (`alembic upgrade head`).

```bash
# o migrare nouă, după ce schimbi modelele din backend/app/db/models/
docker compose run --rm --user "$(id -u):$(id -g)" backend alembic revision --autogenerate -m "ce s-a schimbat"
# testele (SQLite în memorie, aceleași modele)
docker compose exec backend python -m pytest -q tests
```

Straturile backendului, fiecare cu rolul lui:

| Director | Ce conține |
|---|---|
| `app/db/` | vocabularul fix, modelele (nomenclatoare, orar, conturi, timp), engine-ul |
| `app/domain/` | logică pură: an universitar, numerotarea săptămânilor, ierarhia formațiunilor, săli, slug |
| `app/importuri/` | CSV → plan de import (fără scrieri) → aplicare într-o singură tranzacție |
| `app/admin/` | rutele `/api/admin/*`, câte un fișier pe acțiune; doar pentru admini |

## Panoul de admin

- **Încărcare orar**: un CSV cu un rând pe activitate (`formatiune, zi, ore, materie` obligatorii;
  `profesor, tip, frecventa, saptamani, semigrupa, sala, tinte` opționale; șablon descărcabil din
  pagină). Întâi se verifică (erori pe linie, avertismente, formațiunile recunoscute), apoi se aplică:
  orele semestrului ales sunt înlocuite. Aici se alege și perioada implicită.
- **Citire de pe site**: „Caută pe site-ul FMI” găsește linkurile orarului grupelor și al profesorilor
  pe semestre; alegi unul și pornești citirea. Serviciul `cititor` (imaginea `backend/Dockerfile.cititor`,
  cu Chromium și OCR local) capturează PDF-ul din Drive, îl citește și îl verifică cu orarul profesorilor
  (nume întregi). Activitățile nesigure apar într-o coadă, cu decupajul celulei: le corectezi, confirmi
  sau omiți, apoi importul trece prin aceeași verificare ca un CSV. Nimic nu rulează automat: fără o
  citire pornită din panou, serviciul nu accesează site-ul. Capturile stau în `./data/capturi/`.
- **Structura anului**: perioadele anului universitar (didactică, vacanțe, sesiuni, restanțe,
  licență, zile libere) și săptămânile rezultate (SI/SP). Anul trebuie completat până pe 30 septembrie.
- **Generator de orare**: vezi secțiunea de mai jos.
- **Schema**: diagrama tabelelor și a cheilor străine, cu rândurile fiecărei tabele (doar citire).

Fără Keycloak, pune `ORAR_DEV_USER=1` și `ORAR_DEV_ADMIN=1` în `.env` ca utilizatorul demo să fie admin.

## Generatorul de orare

Problema e tratată ca University Course Timetabling (UCTP), cu **OR-Tools CP-SAT**. Codul e în
`backend/app/generator/`, rulările le execută serviciul `generator` din `docker-compose.yml`
(aceeași imagine ca backendul), care ia joburi din tabela `GEN_RULARE` (`SELECT … FOR UPDATE SKIP LOCKED`).

| Fișier | Rol |
|---|---|
| `instanta.py` | date pure: atomii de studenți (frunzele ierarhiei), straturile de săptămâni (impar/par, „sapt 1-7”), domeniile, configurarea și ponderile |
| `verificare.py` | verificatorul independent: încălcările hard și costul pe termeni pentru orice orar; e autoritatea pentru raport și publicare |
| `model.py` | constructorul CP-SAT (timp; săli; vecinătăți), cu asumpții pentru diagnostic și modul elastic |
| `constructiv.py` | euristica de pornire (câteva secunde) |
| `rezolva.py` | preverificări → orar inițial → reparare locală (sau modelul complet) → săli → LNS |
| `conflicte.py` | nucleul de conflict (IIS) prin asumpții + filtru de eliminare |
| `date.py`, `worker.py`, `cli.py` | baza de date, coada, linia de comandă |

Pași în panoul de admin (**Generator de orare**):
1. **Pregătire**: preia cerințele din orarul publicat (fiecare activitate devine o cerință, iar orarul
   actual devine varianta-reper), completează categoria/capacitatea sălilor, numărul de studenți și
   câte opționale alege un student din fiecare pachet. Preverificările spun ce e sigur imposibil.
2. **Disponibilitate**: orele indisponibile / preferate ale fiecărui profesor (deocamdată le
   completează adminul; din contul profesorului, după mutarea autentificării pe `USER`).
3. **Rulări**: pornește o generare (limită de timp, ore pe zi, ore legate, mod elastic, ponderi) sau un
   diagnostic; progresul se vede în timp real, iar o rulare se poate anula (păstrează cea mai bună soluție).
4. **Variante**: raportul de cost, orarul pe grupă / profesor / sală, mutarea unei activități (efectul
   se vede înainte de salvare), blocări, re-optimizare pe o vecinătate și **publicare** în orarul public.

Din linia de comandă, pentru măsurători: `docker compose exec backend python -m app.generator.cli --perioada 2026-2027/1 --limita 300`.

## SSO real (Keycloak)

1. Pornește SSO-ul ASMI (proiect separat `../SSO-ASMI`):
   ```bash
   cd ../SSO-ASMI && docker compose up -d && ./scripts/configure-orarul.sh asmi-prod
   ```
2. Copiază `.env.example` în `.env` și completează:
   ```bash
   cp .env.example .env
   ```
   - `ORAR_SSO_ISSUER=http://localhost:8080/realms/asmi-prod`
   - `ORAR_SSO_CLIENT_SECRET=` secretul din Keycloak (Clients → `orarul-salilor-web` → Credentials)
   - `ORAR_DEV_USER=0`
3. `docker compose up -d --build` și apasă „Conectează-te”.

Backend-ul rulează pe `localhost:8347` pentru a coincide cu redirect URIs deja configurate în
Keycloak pentru clientul `orarul-salilor-web` (`http://localhost:8347/*`).

## Paletă (tokeni Tailwind, în `frontend/src/index.css`)

| Token | Hex | Rol |
|---|---|---|
| `canvas` | `#04111f` | fundal navy-închis |
| `surface` / `surface-2` | `#0a1a2e` / `#0e2238` | carduri / hover |
| `line` | `#15304a` | borduri |
| `ink` / `ink-muted` | `#f2f7fb` / `#8fb0c7` | text alb / secundar |
| `accent` / `accent-strong` | `#3fb0e4` / `#67c6ef` | accent electric ASMI |
| `navy` | `#01224c` | brand |
