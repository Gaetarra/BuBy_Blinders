# Buby Rent

Applicazione web per noleggio di auto, furgoni ed e-bike su 5 sedi (Laboratorio Integrato ITS · Caso 3 · **presentazione finale 22 gennaio 2027**).

**Stack:** FastAPI · PostgreSQL 16 · Redis (refresh token JWT) · Alembic · React 19 + TanStack · Docker Compose (profili dev/prod) · GitHub Actions CI/CD.

Per i dettagli tecnici completi vedi [DOCUMENTAZIONE.md](../DOCUMENTAZIONE.md); per la guida alla presentazione vedi [DEMO.md](./DEMO.md).

---

## Avvio rapido

### Sviluppo (hot-reload, Mailpit, pgAdmin)

```bash
cp -n .env.example ../.env        # poi imposta i valori richiesti in ../.env
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env up --build
```

- Frontend (area clienti + dashboard): http://localhost:3000
- API: http://localhost:8000 — OpenAPI interattiva su `/docs`
- Health: http://localhost:8000/health · Mailpit: http://localhost:8025 · pgAdmin (sola lettura): http://localhost:8080

**Email**: in dev/demo la coda finisce su **Mailpit** (UI su `:8025`, offline e riproducibile).
In produzione valorizza `SMTP_*`/`MAIL_FROM` verso un provider reale (SPF/DKIM/DMARC, DPA):
stesso codice, nessuna modifica. Il lettore IMAP in entrata è fuori scope salvo requisito esplicito.

### Produzione

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file ../.env up -d --build
# In produzione serve un reverse proxy per HTTPS; le porte API non sono esposte.
```

### Scalabilità (profile `scale`, roadmap docs/ROADMAP-SCALABILITA.md)

```bash
# PgBouncer (transaction pooling) + read replica in sola lettura
docker compose --profile scale -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env up -d
# in ../.env:
#   DATABASE_URL=postgresql+psycopg2://<user>:<pass>@pgbouncer:5432/<db>
#   DATABASE_READ_URL=postgresql+psycopg2://<user>:<pass>@db-replica:5432/<db>
```

Senza profile `scale` lo stack usa il solo `db` (comportamento storico). Letture e scritture
restano separate anche in dev: `get_db_read` degrada sul primario se `DATABASE_READ_URL` è vuota.

### Dati del team DAI (5 sedi, 150 veicoli, 11.306 prenotazioni, KPI e previsioni)

```bash
./carica_dati_dai.sh --analytics   # importa anche KPI mensili e previsioni domanda
```

Le migrazioni Alembic (15 revisioni, 0001→d4e5) sono applicate automaticamente all'avvio dell'API; il worker parte solo quando l'API è sana.

---

## Variabili d'ambiente (da `.env.example`)

| Variabile | Obbligatoria | Descrizione |
|-----------|--------------|-------------|
| `POSTGRES_USER/PASSWORD/DB` | Sì | Database PostgreSQL |
| `SECRET_KEY` | Sì | Firma JWT (`python -c "import secrets; print(secrets.token_hex(32))"`) |
| `ENCRYPTION_KEYS` | Sì | Chiavi Fernet dati personali (prima cifra, tutte decifrano) |
| `BLIND_INDEX_KEY` | Sì | HMAC per ricerca email senza chiaro |
| `ADMIN_EMAIL/PASSWORD`, `OPERATORE_PASSWORD`, `CEO_EMAIL/PASSWORD` | Sì | Utenti creati al primo avvio |
| `ENVIRONMENT` | Sì | `development`/`production` (chiavi dev bloccano l'avvio in prod) |
| `CORS_ORIGINS`, `VITE_API_URL` | Sì | Origini autorizzate e URL API per il frontend |
| `SMTP_*`, `MAIL_FROM` | Prod | Email reali (in dev si usa Mailpit) |
| `RETENTION_HOUR` | No | Ora del job giornaliero di retention (default 3) |
| `REDIS_URL` | Sì | URL Redis per refresh token e blacklist JWT (es. `redis://redis:6379`) |
| `DATABASE_URL` / `DATABASE_READ_URL` | No | Con profile `scale`: scritture via PgBouncer e letture via read replica; vuoto = db unico (default, sviluppo e test) |
| `S3_ENDPOINT/S3_BUCKET/S3_ACCESS_KEY/S3_SECRET_KEY` | No | Storage foto S3-compatible: MinIO demo (`--profile s3`) o Cloudflare R2 in produzione; vuoto = filesystem locale |
| `PGADMIN_*` | Solo dev | Console pgAdmin (solo nel profilo dev) |

⚠️ In produzione non usare mai i default: `.env.example` non contiene password precompilate.

---

## Area clienti (frontend)

| Rotta | Funzione |
|-------|----------|
| `/clienti/login` | Login e registrazione cliente (consenso privacy) |
| `/clienti/veicoli` | Ricerca per sede/date/categoria con **prezzi dal modello predittivo DAI** |
| `/clienti/prenotazione` | Riepilogo e conferma con prezzo, assicurazione extra, cauzione, assistenza stradale e km illimitati selezionabili |
| `/clienti/prenotazioni` | Prenotazioni attive e storico |
| `/clienti/segnalazioni` | Wizard segnalazione danno con upload foto (MIME validato, 5 MB) |

Dashboard operatore/CEO (`/dashboard`): flotta per sede, prenotazioni, fermi prioritari, **KPI DAI** (ricavi, valutazioni, giorni di fermo e noleggi), grafico **previsioni domanda** per sede, **operatività sede** (check-in/check-out con ispezione, foto e danni), gestione utenti (admin) e sicurezza account (MFA). La percentuale di utilizzo non viene mostrata.

L'import DAI (`python -m app.import_dai /dai`) carica le tariffe da `dai/export_app/tariffe.csv` (assegnando di default `foto_tipologia_url = /foto-tipologie/<slug>.webp` se assente dal CSV) e le associa ai veicoli tramite `dai/files/flotta_con_tariffe.csv` (anche per le e-bike identificate da `codice_asset`). Nell'area clienti (`/clienti/veicoli`, `/clienti/prenotazione`, `/clienti/prenotazioni`) è possibile aggiungere foto specifiche per ciascuno dei 48 modelli base in `frontend/src/assets/foto-modelli/` (`.webp`, `.png`, `.jpg`, `.jpeg`; guida nel `README.md` della cartella), con fallback automatico alla foto di tipologia e al placeholder Buby Rent. Il supplemento per km illimitati e l'assistenza stradale sono mostrati e confermabili quando la tariffa valida ne definisce il prezzo (campi `supplemento_km_illimitati_giorno_eur` e `assistenza_stradale_giorno_eur`).

## Utenti demo (cambia le password in `.env`)

| Ruolo | Email | Password |
| --- | --- | --- |
| admin | `admin@buby.it` | `admin12345` |
| operatore (Torino Lingotto) | `operatore.lingotto@buby.it` | `operatore12345` |
| CEO (sola lettura) | `buby@buby.it` | `buby12345` |

I clienti si registrano con `POST /auth/register` (`accetta_privacy: true`).

---

## Migrazioni database

```bash
docker compose exec api alembic current                                   # revisione applicata
docker compose exec api alembic revision --autogenerate -m "descrizione"  # dopo una modifica ai modelli
docker compose exec api alembic upgrade head                              # applica
docker compose exec api alembic downgrade -1                              # annulla l'ultima
```

- Il test `tests/test_migrazioni.py` fallisce se modelli e migrazioni non coincidono.
- DB creato col vecchio `create_all()`: allineare una volta con `alembic stamp 0001`, poi `upgrade head`.
- Catena: `0001` baseline → `0002` rimozione Supabase → `0003` analytics → `0004` kpi_sede_mese + previsioni_domanda (DAI) → `0005` foto + access_log → `0006` tariffe e opzioni prenotazione → `ecfd7` schema completo DAI → `e76d7` assistenza stradale → `5b8f0` opzioni extra → `b7e09` relazione veicolo-prenotazioni → `4bec` default assistenza stradale → `93395` foto tipologia URL tariffe → `c3f8` full-text search segnalazioni (solo PostgreSQL).

---

## Endpoint API (44)

| Area | Endpoint | Accesso |
|------|----------|---------|
| **Auth & GDPR** | `POST /auth/register`, `POST /auth/login`, `GET/PATCH/DELETE /auth/me`, `GET /auth/me/dati` | Pubblico / Autenticato |
| **Veicoli** | `GET /veicoli/disponibili`, `PATCH /{id}/stato`, `POST /{id}/rientro-servizio` | Pubblico / Operatore,Admin |
| **Prenotazioni** | `GET/POST /prenotazioni`, `POST /{id}/annulla` (solo prenotazione propria cliente), `POST /{id}/checkin`, `POST /{id}/checkout`, `GET /{id}/ispezioni` | Autenticato / Operatore,Admin |
| **Segnalazioni** | `GET/POST /veicoli/{id}/segnalazioni` (GET con `?q=` full-text; POST con `foto_ids`, max 5 foto) | Autenticato (cliente per le proprie) |
| **Segnalazioni cliente** | `GET /clienti/segnalazioni` | Cliente (storico proprio con foto allegate) |
| **Manutenzioni** | `GET/POST /veicoli/{id}/manutenzioni` | Operatore,Admin,CEO (lettura) |
| **Trasferimenti** | `GET/POST /veicoli/{id}/trasferimenti`, `PATCH /trasferimenti/{id}/stato` | Operatore,Admin |
| **Dashboard** | `/dashboard/flotta`, `/dashboard/fermi`, `/dashboard/sedi`, `/dashboard/operatori`, `/dashboard/comunicazioni` (+ assegnazione), `/dashboard/clienti` | Operatore (solo sede) / Admin / CEO (lettura) |
| **Foto** | `POST /foto`, `GET /foto`, `GET /foto/{id}`, `DELETE /foto/{id}` | Autenticato (scope sede/proprietà) |
| **Admin** | `GET/POST/PUT/DELETE /admin/utenti`, `GET /admin/audit` | Admin |
| **Analytics (KPI)** | `POST /analytics/kpi/genera`, `GET /analytics/kpi/sede/{id}`, `/kpi/tutte`, `/kpi/overview` | Operatore (sua sede) / Admin, CEO |
| **Analytics (prezzi ML)** | `POST/GET /analytics/previsioni`, `GET /analytics/previsioni/miglior-prezzo` (anche cliente), `POST /analytics/previsioni/importa` | Operatore / Admin |
| **Analytics (classificazioni ML)** | `POST/GET /analytics/classificazioni`, `GET .../pending`, `PATCH .../valida`, `POST .../importa` | Operatore / Admin |
| **Analytics (domanda DAI)** | `GET /analytics/kpi-dai/sede/{id}`, `GET /analytics/kpi-dai/riepilogo`, `GET /analytics/previsioni-domanda` | Operatore (sua sede) / Admin, CEO |
| **Sistema** | `GET /health` | Pubblico |

Errore standard: `401` senza token valido, `403` ruolo insufficiente, `409` conflitto (es. doppia prenotazione), `422` dati non validi. Dettagli completi su `/docs`.

---

## Privacy by design (GDPR)

- **Cifratura applicativa** Fernet (AES-128-CBC + HMAC-SHA256) di nome/email clienti e utenti; ricerca via **blind index** HMAC (l'email in chiaro non esiste nel DB).
- **Minimizzazione**: form raccolgono solo il necessario; campi futuri valutati prima dell'aggiunta.
- **Audit nominativo** (`AccessLog`): traccia chi accede ai dati personali — export/rettifica/cancellazione GDPR, lettura clienti, foto — **senza mai scrivere i dati nei log**; consultazione admin-only.
- **Retention automatica** (art. 5): job giornaliero nel worker — email inviate 90gg, clienti inattivi 2 anni anonimizzati, foto orfane 3 anni, audit 5 anni; CLI `python -m app.retention`.
- **Diritti interessati**: export (artt. 15/20), rettifica (16), cancellazione con anonimizzazione (17) via API; le prenotazioni restano per obbligo contabile (17.3.b).
- **Foto**: file con nome random, mai serviti come static files, sempre via API autorizzata. Con backend S3 configurato (MinIO demo / R2 produzione) il download passa da un URL firmato a scadenza emesso dopo audit e controllo permessi.
- In `ENVIRONMENT=production` l'API **non parte** se usa chiavi di sviluppo.

---

## Test

```bash
docker build -f api/Dockerfile.test -t buby-rent-api-tests ./api
docker run --rm buby-rent-api-tests                      # 85 test (API, migrazioni, import DAI, upload/audit/retention, storage S3, ricerca, partizioni, foto-segnalazioni, disponibilità-impegni, lockout, export DAI, verifica email, MFA, ispezioni-foto)
docker run --rm buby-rent-api-tests python -m pytest -q tests/test_api.py::test_booking_overlap_returns_conflict
```

Frontend (Vitest + TypeScript):

```bash
docker run --rm --volume "$PWD/frontend:/app" --volume /app/node_modules --workdir /app \
  oven/bun:1-alpine sh -c 'bun install --frozen-lockfile && bun run test && bunx tsc --noEmit'
```

E2E (Playwright, backlog §9.4):

```bash
cd buby-rent/frontend
bun run test:e2e:install   # chromium, una sola volta
bun run test:e2e           # spec disponibili (avvia/riusa il dev server su :5199)
bun run test:e2e:demo      # solo smoke demo: non richiede backend
E2E_BASE_URL=http://localhost:3000 bun run test:e2e   # contro il frontend dei container
```

Le spec `@demo` non toccano backend né database (sessione dimostrativa in
memoria); le `@stack` si auto-escludono se l'API (`E2E_API_URL`, default
`http://localhost:8000`) non è raggiungibile. In CI gira `@demo` (job
`e2e-demo`); le `@stack` sono per prove.manuali con stack attivo.

Copertura: autenticazione e permessi per ruolo, sovrapposizioni prenotazioni (concorrenza con `SELECT … FOR UPDATE`), check-in/check-out con danni, comunicazioni per sede, privacy dei log, **upload foto** (MIME, dimensione, path traversal, permessi), **audit senza dati personali**, **retention** (email, clienti, foto), **migrazioni allineate ai modelli**, **import DAI idempotente**.

---

## CI/CD

Pipeline GitHub Actions (`.github/workflows/ci-cd.yml`):

1. **Lint & Test** — Ruff, Black, MyPy, pytest (SQLite + PostgreSQL 16)
2. **Frontend** — ESLint, TypeScript check
3. **Build** — immagini multi-stage (`api`, `worker`, `frontend`) su GHCR con cache GHA
4. **Deploy** — staging automatico su `develop`, produzione su release tag

---

## Struttura del progetto

```
buby-rent/
├── docker-compose.yml            base (production-ready)
├── docker-compose.dev.yml        override sviluppo (Mailpit, pgAdmin, hot-reload, porta API)
├── docker-compose.prod.yml       override produzione (repliche, risorse, log, rolling update)
├── .env.example                  template senza segreti di default
├── DEMO.md                       guida alla presentazione finale
├── carica_dati_dai.sh            import dati + analytics del team DAI
├── db/init/10-admin-readonly.sh  ruolo PostgreSQL read-only per pgAdmin
├── api/
│   ├── Dockerfile                multi-stage: builder → development | production (non-root)
│   ├── alembic/                  15 migrazioni versionate
│   └── app/
│       ├── main.py               FastAPI, CORS, logging richieste, 13 router
│       ├── models.py             21 tabelle (cifratura Fernet + blind index, schema DAI)
│       ├── security.py           bcrypt + JWT HS256 + refresh token Redis (ruolo sempre riletto dal DB)
│       ├── crypto.py, encrypted_types.py, rotate_keys.py
│       ├── availability.py       sovrapposizioni + SELECT FOR UPDATE
│       ├── retention.py          CLI retention (logica in services/)
│       ├── services/             logica di business: admin, analytics, audit,
│       │                         dashboard, ispezioni, manutenzioni, segnalazioni,
│       │                         tariffe, trasferimenti, uploads, retention
│       ├── routers/              13 moduli endpoint (47 rotte)
│       └── tests/                40 test (19 API + 4 migrazioni + 6 import DAI + 11 upload/audit/retention)
└── frontend/
    ├── Dockerfile                multi-stage: builder → development (bun) | production (node, non-root)
    └── src/
        ├── routes/               `/` login staff · `/dashboard` · `/clienti/*` (5 rotte)
        ├── lib/api.ts            client API tipizzato
        ├── lib/labels.ts         sedi, stati, ruoli, icone
        └── components/ui/        shadcn/ui
```

---

## Da fare (sviluppi futuri)

- [x] Componenti React di upload foto nel wizard segnalazioni (upload via `POST /foto`, allegato con `foto_ids`, tabella `segnalazione_foto`)
- [x] Verifica email al registro (link via coda email, token Redis 24h); provider SMTP in produzione = solo configurazione (`SMTP_*`, free tier + DPA), Mailpit resta strumento dev/demo
- [x] MFA per operatori/admin (TOTP + recovery), refresh token, blocco dopo tentativi falliti
- [x] Disponibilità temporale con manutenzioni/trasferimenti pianificati
- [ ] Deploy cloud con reverse proxy HTTPS e monitoraggio (Prometheus/Grafana)
- [x] Test end-to-end browser (Playwright: smoke `@demo` in CI, spec `@stack` manuali)

---

*Progetto Laboratorio Integrato · ITS Academy ICT Piemonte · Team WSA + DAI · Caso 3 Buby Rent*
