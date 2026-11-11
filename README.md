# Orarul Sălilor

Orarul Facultății de Matematică și Informatică (Universitatea din București), făcut pentru
ASMI. Backend FastAPI + frontend React/Tailwind, temă dark „terminal meets modern”.

Acum: **prima pagină** (structura de L întors — bară sus + meniu lateral) + **SSO** (Keycloak
ASMI, flux BFF). Se dezvoltă un feature la un moment dat.

## Pornire (totul în Docker)

```bash
docker compose up -d --build
```

- Frontend: http://localhost:5173
- Backend:  http://localhost:8347  (`/api/me`, `/auth/*`, `/healthz`)

Implicit rulează în **mod demo** (`ORAR_DEV_USER=1`): apasă „Conectează-te · Cont ASMI” ca să
vezi starea autentificată, fără Keycloak.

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
