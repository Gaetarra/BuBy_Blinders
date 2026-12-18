# Integrazione frontend e backend

## Scopo

Collegare il frontend React 19 / TanStack Start all'API FastAPI di Buby Rent e rendere riproducibili build, avvio e verifica in **modalità locale containerizzata** (Docker/Podman Compose) con **storage foto su filesystem locale**.

## Implementazione

### Frontend

- Autenticazione locale tramite l'API FastAPI (`POST /auth/login`, `POST /auth/register`, `POST /auth/login/mfa`, `POST /auth/logout`). **Supabase Auth è stato rimosso** (migrazione `0002_rimuovi_tabella_identita_supabase`).
- La sessione viene conservata in `sessionStorage` (`buby.session` in `src/lib/session.ts`): viene svuotata alla chiusura del tab, non persiste in `localStorage` e scade al superamento del claim `exp` del JWT.
- Il client API tipizzato (`src/lib/api.ts`) invia il token Bearer e gestisce errori HTTP e di rete.
- Rotte implementate (file-based in `src/routes/`):
  - `/` — login staff (con passo MFA TOTP se attivo) e accesso rapido alla modalità dimostrativa offline (`src/lib/demo.ts`);
  - `/dashboard` — vista operatore (confinata alla propria sede lato server), admin (con selettore sede e gestione utenti) e CEO (tutte le sedi, sola lettura): flotta e cambio stato, prenotazioni e check-in/check-out con ispezione e foto, fermi prioritari, manutenzioni, trasferimenti, **segnalazioni con ricerca `?q=` e validazione ML**, **comunicazioni interne cifrate**, **KPI economici DAI (incluso Utilizzo flotta %, per la propria sede lato operatore e su tutte le sedi per admin/CEO)**, grafico **previsioni domanda (`ridge_v1`)** e sicurezza account (MFA);
  - `/clienti/login`, `/clienti/veicoli`, `/clienti/prenotazione`, `/clienti/prenotazioni`, `/clienti/segnalazioni` — registrazione con consenso privacy, ricerca veicoli disponibili con listino DAI 2025–2027 e override dinamico `previsioni_prezzo.csv`, prenotazione con extra, gestione noleggi con **proroga** e annullamento, wizard segnalazioni con upload foto sicuro.

### API, autorizzazioni e storage foto

- Autenticazione locale **JWT HS256** (`security.py`) con access token breve (`ACCESS_TOKEN_MINUTES`, claim `jti`), refresh token opaco in Redis (TTL 30 giorni, rotazione su `POST /auth/refresh`), revoca immediata via blacklist Redis su `POST /auth/logout`, blocco temporaneo dopo 5 tentativi falliti (`HTTP 423`, 15 min) e MFA TOTP per staff.
- Ruolo e sede vengono sempre riletti dal database a ogni richiesta (`deps.py`), mai dal payload del token.
- CORS accetta origini esplicite tramite `CORS_ORIGINS`; il wildcard `*` è rifiutato all'avvio.
- **Storage foto confermato per la demo: filesystem locale** (`UPLOAD_DIR=/code/uploads`, lasciando vuote le variabili `S3_*` in `../.env`). I file sono salvati con nome UUID casuale su `./uploads` (montato su `/code/uploads` sia in `api` sia in `worker` per la retention GDPR) e serviti esclusivamente tramite `GET /foto/{id}` autenticato con controllo sede/proprietà e audit. Il backend S3-compatible (`services/storage.py`) resta predisposto per un'eventuale evoluzione futura (es. Cloudflare R2).

### Containerizzazione locale (Docker / Podman Compose)

- `frontend/Dockerfile` (multi-stage): usa Bun (`oven/bun:1-alpine`) in `development` e in build, poi Node.js 22 (`node:22-alpine`, utente non-root `appuser`) per eseguire il server Nitro `node-server` in `production`.
- `api/Dockerfile` (multi-stage): Python 3.12 slim con target `development` (hot-reload) e `production` (utente non-root `appuser`, directory `/code/uploads` e `/code/logs` predisposte).
- All'avvio, `api` esegue automaticamente `alembic upgrade head` (18 migrazioni, `0001` → `d8e9f0a1b2c3`, 22 tabelle); `frontend` e `worker` attendono lo stato `healthy` di `api` e `db`.
- Lo schema è gestito esclusivamente da **Alembic**; `create_all()` è usato solo nei test unitari.

## Configurazione locale containerizzata

Il file ambiente usato da Compose è `../.env` rispetto a `buby-rent/` (copiare da `buby-rent/.env.example` e valorizzare chiavi e password sicure, senza mai committare segreti).

Valori principali per la demo locale containerizzata con foto su filesystem locale:

```env
VITE_API_URL=http://localhost:8000
CORS_ORIGINS=http://localhost:3000
PUBLIC_URL=http://localhost:8000
SEED_DATI_MOCK=false
UPLOAD_DIR=/code/uploads
S3_ENDPOINT=
SMTP_HOST=mailpit
SMTP_PORT=1025
SMTP_STARTTLS=false
REDIS_URL=redis://redis:6379
```

Avvio e caricamento dati DAI, dalla cartella `buby-rent/`:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env up --build -d
./carica_dati_dai.sh --analytics
```

- Frontend (clienti + dashboard): `http://localhost:3000`
- API e OpenAPI (71 operazioni): `http://localhost:8000` e `http://localhost:8000/docs`
- Health check API: `http://localhost:8000/health`
- Mailpit (email in uscita): `http://localhost:8025`
- pgAdmin (sola lettura DB): `http://localhost:8080`

Non serve cancellare il volume database per ricostruire le immagini; usare `down -v` solo per reset completo o dopo aver cambiato le password di seed in `../.env`.

## Verifiche eseguite (al 2026-12-17)

- **Stack containerizzato live su Podman (`carica_dati_dai.sh --analytics`):** tutti i 7 servizi attivi (`db`, `redis`, `mailpit`, `pgadmin`, `api` `:8000`, `worker`, `frontend` `:3000`); import reale su PostgreSQL 16 completato con **0 scarti** su tutti i 9 dataset DAI (5 sedi, 150 veicoli, 38 tariffe, 11.306 prenotazioni, 1.864 manutenzioni, 3.439 segnalazioni, 3.439 classificazioni ML, 65 KPI, 60 previsioni domanda, 60 previsioni prezzo).
- **Verifiche live su PostgreSQL 16, foto locali e Mailpit:** `alembic current` su `d8e9f0a1b2c3 (head)` (22 tabelle, indice GIN `ix_segnalazioni_testo_tsv` con 26 hit su `?q=graffio`, `access_log` partizionata mensilmente, ruolo `buby_admin_ro`); concorrenza reale `SELECT ... FOR UPDATE` (`[201, 409]` su 2 richieste simultanee); `proroga`, `annulla` e GDPR `DELETE /auth/me` + `GET /admin/audit` (`utente_id=NULL`); upload/download/delete foto locali in `buby-rent/uploads/` verificate sia su host sia dentro `worker` (`/code/uploads`); consegna reale di 3 email da `worker` a Mailpit (`:8025`).
- API: **94 test pytest** superati (incluse 18 migrazioni Alembic, import DAI idempotente, upload/download/retention foto locali, cancellazione GDPR con chiavi esterne attive, proroga noleggio, segnalazioni e classificazioni ML, MFA, lockout, verifica email, audit).
- Frontend: **28 test Vitest** superati (7 file), `tsc --noEmit` (0 errori), ESLint senza Prettier (0 errori).
- CI GitHub Actions (`.github/workflows/ci-cd.yml`) riallineata ai percorsi reali (`./buby-rent/api`, `./buby-rent/frontend`), a Bun e alla verifica PostgreSQL 16.

## Attività residue e limiti noti

- Restano da completare prima della demo finale (22 gennaio 2027): esecuzione Playwright `@demo`/`@stack` contro `:3000`/`:8000`, rotazione delle password demo di default in `.env` (e rimozione di `.env` dal tracking git) e revisione umana DAI di Felipe.
- La sessione salvata in `sessionStorage` viene persa alla chiusura del tab (scelta intenzionale di sicurezza rispetto a `localStorage`).
- L'accesso remoto / deploy cloud con reverse proxy HTTPS e l'eventuale passaggio a storage S3/R2 restano evoluzioni future oltre la demo locale containerizzata.

Per la documentazione completa dell'architettura, dei dati e delle API vedi [DOCUMENTAZIONE.md](../DOCUMENTAZIONE.md), [CONTRATTO-DATI.md](../docs/CONTRATTO-DATI.md) e [README.md](./README.md).
