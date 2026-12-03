# Buby Rent

Applicazione web per noleggio di auto, furgoni ed e-bike (Laboratorio Integrato ITS, caso 3).

Stack: FastAPI, PostgreSQL, Docker Compose e frontend React/TanStack compilato e servito con Nitro su Node.js.

Per i dettagli dell'integrazione frontend/API, autenticazione e container, vedi [INTEGRAZIONE-FRONTEND-BACKEND.md](./INTEGRAZIONE-FRONTEND-BACKEND.md).

## Migrazioni database

Lo schema è versionato con [Alembic](https://alembic.sqlalchemy.org/) (`api/alembic/`).
`docker compose up` applica da solo `alembic upgrade head` prima di avviare l'API;
il worker parte solo dopo che l'API è sana, cioè a migrazioni concluse.

```bash
# da buby-rent/, con i container attivi
docker compose exec api alembic current                                   # revisione applicata
docker compose exec api alembic revision --autogenerate -m "descrizione"  # nuova migrazione dopo aver modificato i modelli
docker compose exec api alembic upgrade head                              # applica
docker compose exec api alembic downgrade -1                              # annulla l'ultima
```

Regole:

- Dopo ogni modifica a `models.py` creare la migrazione e **rileggerla** prima del commit; il test `tests/test_migrazioni.py` fallisce se modelli e migrazioni non coincidono.
- Non modificare una migrazione già condivisa: crearne una nuova.
- **Database già esistente** (creato con il vecchio `create_all()`): allinearlo una sola volta con `docker compose exec api alembic stamp 0001`, poi `alembic upgrade head`. In alternativa ricrearlo con `docker compose down -v`.
- Senza Docker, dalla cartella `api/`: `DATABASE_URL=... alembic upgrade head`.

## Avvio

### Sviluppo (con Mailpit, pgAdmin, hot-reload)

```bash
cp -n .env.example ../.env
# Imposta i valori richiesti nel file ../.env (vedi sezione Variabili d'ambiente).
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env up --build
```

- Frontend React (hot-reload): http://localhost:3000
- API (hot-reload): http://localhost:8000 (documentazione interattiva su /docs)
- Health check: http://localhost:8000/health
- Mailpit (UI email dev): http://localhost:8025
- pgAdmin (PostgreSQL, sola lettura): http://localhost:8080

### Produzione

```bash
cp -n .env.example ../.env
# Imposta TUTTI i valori richiesti nel file ../.env (nessun default per segreti).
# In produzione usa un reverse proxy (nginx/Traefik) per terminazione HTTPS.
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file ../.env up -d --build
```

## Variabili d'ambiente (da `.env.example`)

| Variabile | Obbligatoria | Descrizione |
|-----------|--------------|-------------|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Sì | Database PostgreSQL |
| `ENVIRONMENT` | Sì | `development` o `production` (in production le chiavi di sviluppo bloccano l'avvio) |
| `CORS_ORIGINS` | Sì | Origini browser autorizzate, separate da virgola |
| `VITE_API_URL` | Sì | URL API per il frontend |
| `SECRET_KEY` | Sì | Chiave JWT (genera: `python -c "import secrets; print(secrets.token_hex(32))"`) |
| `ENCRYPTION_KEYS` | Sì | Chiavi Fernet per cifratura dati personali (genera: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`) |
| `BLIND_INDEX_KEY` | Sì | Chiave HMAC per blind index email (diversa da SECRET_KEY) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Sì | Credenziali admin |
| `OPERATORE_PASSWORD` | Sì | Password operatori demo |
| `CEO_EMAIL`, `CEO_PASSWORD` | Sì | Credenziali CEO |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_STARTTLS`, `MAIL_FROM` | Sì (prod) | Configurazione SMTP per email |
| `PGADMIN_DEFAULT_EMAIL`, `PGADMIN_DEFAULT_PASSWORD`, `PGADMIN_RO_USER`, `PGADMIN_RO_PASSWORD` | Solo dev | pgAdmin (solo in `docker-compose.dev.yml`) |
| `SEED_DATI_MOCK` | No | `true` (default) = seed demo; `false` = solo sedi/utenti, dati da DAI |

⚠️ **In produzione non usare i default**: imposta tutti i valori e usa segreti forti. Le chiavi di sviluppo bloccano l'avvio se `ENVIRONMENT=production`.

## Autenticazione

Login con `POST /auth/login` (campi `username` = email e `password`), che restituisce un token JWT da inviare nell'header `Authorization: Bearer <token>`. Su `/docs` usa il pulsante Authorize.

I clienti si registrano con `POST /auth/register` (serve `accetta_privacy: true`).

**Autenticazione solo JWT proprietario** (Supabase rimosso in Phase 2).

## Accesso al database con pgAdmin

L'admin può consultare PostgreSQL dalla console web pgAdmin su http://localhost:8080 (solo profilo dev).
Il ruolo `PGADMIN_RO_USER` (default `buby_admin_ro`) ha solo `SELECT` su schema e tabelle.
Lo script `db/init/10-admin-readonly.sh` viene eseguito dal container `db` alla prima inizializzazione del volume `pgdata`.

## Protezione dei dati (GDPR)

- Nome ed email dei clienti e l'email di login sono cifrati nel database (Fernet).
- La ricerca dell'email usa un'impronta HMAC con chiave separata (blind index).
- Le password sono hash bcrypt.
- Imposta in `.env` chiavi vere e fanne un backup separato dal database: senza chiavi i dati non si recuperano.

Endpoint GDPR: `GET /auth/me/dati` (esporta i propri dati), `PATCH /auth/me` (rettifica), `DELETE /auth/me` (cancella e anonimizza). Dettagli e checklist in `DOCUMENTAZIONE.md`, sezione 8.

## Funzioni operative

Gli operatori possono usare la dashboard per sede per filtrare la flotta e le prenotazioni attive, registrare check-in/check-out con i dati d'ispezione, e gestire segnalazioni, manutenzioni e trasferimenti. Gli operatori vedono solo la propria sede; gli admin selezionano la sede.

Il campo foto delle ispezioni accetta attualmente un URL. L'upload e la conservazione dei file non sono ancora implementati.

## Dati del team DAI

I dataset puliti del team DAI (`dai/export_app/`) coprono il periodo 01/11/2025 – 10/11/2026 sulle 5 sedi allineate:
1. **Torino Lingotto** (Torino) - 22 veicoli
2. **Alba** (Alba) - 11 veicoli
3. **Bardonecchia** (Bardonecchia) - 10 veicoli
4. **Stresa** (Stresa) - 11 veicoli
5. **Casale Monferrato** (Casale Monferrato) - 10 veicoli

Totale: **64 veicoli** (36 auto, 18 e-bike, 10 furgoni), **4.905 prenotazioni**, **1.442 clienti** unici.

#### Import automatico

```bash
# Esecuzione dalla root del repository:
./carica_dati_dai.sh

# Per importare anche le segnalazioni (classificate provvisoriamente come guasto):
./carica_dati_dai.sh --segnalazioni
```

#### Import manuale

```bash
# 1. Nel file .env imposta: SEED_DATI_MOCK=false
# 2. Da buby-rent/, ricrea il database:
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env down -v
# 3. Avvia i servizi:
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env up -d --build
# 4. Importa veicoli e prenotazioni reali DAI:
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env exec api python -m app.import_dai /dai
```

L'import è completamente idempotente e rilanciabile.

## Test API

I test usano un database SQLite temporaneo e dati fittizi:

```bash
cd buby-rent
docker build -f api/Dockerfile.test -t buby-rent-api-tests ./api
docker run --rm buby-rent-api-tests
```

Per eseguire un singolo test:
```bash
docker run --rm buby-rent-api-tests python -m pytest -q tests/test_api.py::test_booking_overlap_returns_conflict
```

Test coverage: **31 test** (22 API + 4 migrazioni + 5 import DAI).

### Frontend tests

```bash
docker run --rm \
  --volume "$PWD/frontend:/app" \
  --volume /app/node_modules \
  --workdir /app \
  oven/bun:1-alpine \
  sh -c 'bun install --frozen-lockfile && bun run test && bunx tsc --noEmit'
```

## Log delle richieste API

Ogni richiesta API produce una riga in `logs/api.log` con ID richiesta, metodo, percorso (senza query string), status HTTP, durata e tipo di errore. Le risposte 4xx sono warning, 5xx errori. Rotazione a 10 MB, 5 file.

Per correlare una risposta del browser con il log, usa l'header `X-Request-ID`. I log non includono body, header auth, query string o dettagli eccezioni.

```bash
tail -f logs/api.log
```

## Struttura del progetto

```
buby-rent/
├── docker-compose.yml           # Base configuration
├── docker-compose.dev.yml       # Development overrides (Mailpit, pgAdmin, hot-reload)
├── docker-compose.prod.yml      # Production overrides (replicas, resources, logging)
├── .env.example                 # Template variabili d'ambiente
├── README.md
├── carica_dati_dai.sh           # Script import dati DAI
├── db/init/10-admin-readonly.sh # Script init ruolo pgAdmin read-only
├── api/
│   ├── Dockerfile               # Multi-stage: builder, development, production
│   ├── Dockerfile.test          # Test image
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── alembic.ini
│   ├── alembic/                 # Migrazioni Alembic
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── 0001_schema_iniziale.py
│   │       └── 0002_rimuovi_tabella_identita_supabase.py
│   └── app/
│       ├── main.py              # Avvio FastAPI, CORS, 10 router
│       ├── config.py            # Settings da env
│       ├── database.py          # SQLAlchemy engine/session
│       ├── models.py            # 11 tabelle (cifratura Fernet + blind index)
│       ├── schemas.py           # Modelli Pydantic
│       ├── security.py          # bcrypt + JWT
│       ├── crypto.py            # Fernet + HMAC
│       ├── encrypted_types.py   # Colonna StringaCifrata
│       ├── rotate_keys.py       # Rotazione chiavi
│       ├── deps.py              # utente_corrente, richiedi_ruoli
│       ├── availability.py      # Logica disponibilità veicoli
│       ├── seed.py              # Dati demo
│       ├── import_csv.py        # Import CSV generico
│       ├── import_dai.py        # Import dati DAI
│       ├── services/            # Logica di business (6 moduli)
│       │   ├── __init__.py
│       │   ├── dashboard.py     # Flotta, comunicazioni, fermi, operatori, sedi, clienti
│       │   ├── segnalazioni.py  # Segnalazioni veicoli
│       │   ├── manutenzioni.py  # Manutenzioni veicoli
│       │   ├── trasferimenti.py # Trasferimenti tra sedi
│       │   ├── ispezioni.py     # Check-in/check-out prenotazioni
│       │   └── admin.py         # Gestione utenti admin
│       ├── routers/             # Endpoint HTTP (10 moduli)
│       │   ├── __init__.py
│       │   ├── auth.py
│       │   ├── veicoli.py
│       │   ├── prenotazioni.py
│       │   ├── dashboard.py
│       │   ├── segnalazioni.py
│       │   ├── manutenzioni.py
│       │   ├── trasferimenti.py
│       │   ├── trasferimenti_stato.py
│       │   ├── ispezioni.py
│       │   └── admin.py
│       └── tests/               # Test suite (31 test)
│           ├── conftest.py
│           ├── test_api.py
│           ├── test_migrazioni.py
│           └── test_import_dai.py
└── frontend/
    ├── Dockerfile               # Multi-stage: builder, development, production
    ├── package.json, bun.lock
    ├── vite.config.ts
    ├── tsconfig.json
    └── src/                     # React 19 + TanStack Router/Query + shadcn/ui
```

## CI/CD Pipeline

Pipeline GitHub Actions (`.github/workflows/ci-cd.yml`):

1. **Lint & Test** - Ruff, Black, MyPy, pytest (SQLite + PostgreSQL)
2. **Frontend Lint** - ESLint, TypeScript check
3. **Docker Build** - Multi-stage images pushed to GHCR
4. **Deploy Staging** - Auto-deploy su push a `develop`
5. **Deploy Production** - Auto-deploy su release tag

## Endpoint API principali (25)

| Area | Endpoint | Accesso |
|------|----------|---------|
| Auth | `/auth/register`, `/auth/login`, `/auth/me` (GET/PATCH/DELETE), `/auth/me/dati` | Pubblico/Autenticato |
| Veicoli | `/veicoli/disponibili`, `/{id}/stato`, `/{id}/rientro-servizio` | Pubblico/Operatore,Admin |
| Prenotazioni | `/prenotazioni` (GET/POST), `/{id}/checkin`, `/{id}/checkout`, `/{id}/ispezioni` | Autenticato/Operatore,Admin |
| Segnalazioni | `/veicoli/{id}/segnalazioni` (GET/POST) | Operatore,Admin,Cliente |
| Manutenzioni | `/veicoli/{id}/manutenzioni` (GET/POST) | Operatore,Admin |
| Trasferimenti | `/veicoli/{id}/trasferimenti` (GET/POST), `/trasferimenti/{id}/stato` (PATCH) | Operatore,Admin |
| Dashboard | `/dashboard/operatori`, `/dashboard/sedi`, `/dashboard/comunicazioni`, `/dashboard/fermi`, `/dashboard/flotta`, `/dashboard/clienti` | Operatore,Admin,CEO |
| Admin | `/admin/utenti` (GET/POST/PUT/DELETE) | Admin |

Documentazione completa OpenAPI su `/docs` (Swagger UI) o `/redoc`.

## Da fare (prossime fasi)

- [ ] **Fase 4**: Modulo `analytics/` (KPI + pricing ML) con dati DAI
- [ ] **Fase 5**: Frontend area Clienti (login, filtro categoria, prezzi, segnalazione danni)
- [ ] **Fase 6**: Frontend area CEO/Operatore unificata
- [ ] **Fase 7**: Upload foto, audit accessi (`AccessLog`), retention
- [ ] Disponibilità temporale con manutenzioni/trasferimenti