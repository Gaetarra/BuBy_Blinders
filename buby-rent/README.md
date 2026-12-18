# Buby Rent

Applicazione web per noleggio di auto, furgoni ed e-bike su 5 sedi (Laboratorio Integrato ITS · Caso 3 · **presentazione finale 22 gennaio 2027**).

**Stack:** FastAPI · PostgreSQL 16 · Redis (refresh token JWT) · Alembic · React 19 + TanStack · Docker Compose (profili dev/prod) · GitHub Actions CI/CD.

Per i dettagli tecnici completi vedi [DOCUMENTAZIONE.md](../DOCUMENTAZIONE.md), il contratto dati unificato in [CONTRATTO-DATI.md](../docs/CONTRATTO-DATI.md), il dizionario dati in [DIZIONARIO_DATI.md](../dai/DIZIONARIO_DATI.md) e la guida alla presentazione in [DEMO.md](./DEMO.md).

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

### Dati del team DAI (5 sedi, 150 veicoli, 11.306 prenotazioni, 1.864 manutenzioni, 3.439 segnalazioni classificate, KPI e previsioni)

```bash
./carica_dati_dai.sh --analytics   # importa dati operativi, manutenzioni, segnalazioni classificate, classificazioni ML, KPI e previsioni
```

Le migrazioni Alembic (18 revisioni, `0001`→`d8e9f0a1b2c3`, 22 tabelle) sono applicate automaticamente all'avvio dell'API; il worker parte solo quando l'API è sana.

**Modalità confermata per la demo (22 gennaio 2027):** deploy **locale containerizzato** (`docker-compose.yml` + `docker-compose.dev.yml`) e storage foto su **filesystem locale** (`UPLOAD_DIR=/code/uploads`, montato su `./uploads` sia in `api` sia in `worker`, lasciando `S3_ENDPOINT=` vuoto).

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
| `UPLOAD_DIR` | No | Cartella locale foto nei container (default `/code/uploads`, montata su `./uploads` in `api` e `worker`): **confermata per la demo** |
| `S3_ENDPOINT/S3_BUCKET/S3_ACCESS_KEY/S3_SECRET_KEY` | No | Storage S3-compatible opzionale (evoluzione futura es. Cloudflare R2); lasciare vuoto per filesystem locale |
| `PGADMIN_*` | Solo dev | Console pgAdmin (solo nel profilo dev) |
| `CLASSIFICATORE_MODEL_PATH` | No | Percorso dell'artefatto portabile DAI per la classificazione live delle segnalazioni (default `/dai/modelli/classificatore_v1.json.gz`; `"disabled"` per disattivarlo) |

⚠️ In produzione non usare mai i default: `.env.example` non contiene password precompilate.

---

## Area clienti (frontend)

| Rotta | Funzione |
|-------|----------|
| `/clienti/login` | Login e registrazione cliente (consenso privacy) |
| `/clienti/veicoli` | Ricerca per sede/date/categoria con **listino tariffe DAI 2025–2027** (e override dinamico `previsioni_prezzo.csv` sulla finestra ML) |
| `/clienti/prenotazione` | Riepilogo e conferma con prezzo, assicurazione extra, cauzione, assistenza stradale e km illimitati selezionabili |
| `/clienti/prenotazioni` | Prenotazioni attive (con **proroga** e annullamento) e storico |
| `/clienti/segnalazioni` | Wizard segnalazione danno con upload foto (MIME validato, 5 MB) |

Dashboard operatore/CEO (`/dashboard`): flotta per sede, prenotazioni, fermi prioritari, manutenzioni e trasferimenti, **segnalazioni con ricerca full-text `?q=` e validazione ML**, **comunicazioni interne cifrate**, **KPI DAI** (ricavi, **utilizzo flotta %**, valutazioni, giorni di fermo e noleggi — propria sede per operatore, tutte le sedi per admin/CEO), grafico **previsioni domanda (`ridge_v1`)** per sede, **operatività sede** (check-in/check-out con ispezione, foto e danni), gestione utenti (admin) e sicurezza account (MFA). Il CEO opera in sola lettura.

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
- Catena (18 revisioni): `0001` baseline → `0002` rimozione Supabase → `0003` analytics → `0004` kpi_sede_mese + previsioni_domanda (DAI) → `0005` foto + access_log → `0006` tariffe e opzioni prenotazione → `ecfd7` schema completo DAI → `e76d7` assistenza stradale → `5b8f0` opzioni extra → `b7e09` relazione veicolo-prenotazioni → `4bec` default assistenza stradale → `93395` foto tipologia URL tariffe → `c3f8` full-text search segnalazioni (solo PostgreSQL) → `d4e5` partizionamento mensile `access_log` (solo PostgreSQL) → `e5f6` link segnalazioni-foto → `f6a7` verifica email → `c7d8` MFA TOTP → `d8e9` FK utenti `ON DELETE SET NULL` (audit/foto/note/ML).

---

## Endpoint API (71 operazioni HTTP)

| Area | Endpoint | Accesso |
|------|----------|---------|
| **Auth, MFA & GDPR** | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET/POST /auth/verifica-email*`, `POST /auth/mfa/*`, `GET/PATCH/DELETE /auth/me`, `GET /auth/me/dati` | Pubblico / Autenticato |
| **Veicoli** | `GET /veicoli/disponibili`, `PATCH /{id}/stato`, `POST /{id}/rientro-servizio` | Pubblico / Operatore,Admin |
| **Prenotazioni** | `GET/POST /prenotazioni`, `POST /{id}/annulla` (solo prenotazione propria cliente), `POST /{id}/proroga` (cliente proprio, operatore sede, admin), `POST /{id}/checkin`, `POST /{id}/checkout`, `GET /{id}/ispezioni` | Autenticato / Operatore,Admin |
| **Segnalazioni** | `GET/POST /veicoli/{id}/segnalazioni` (GET con `?q=` full-text; POST con `foto_ids`, max 5 foto, e classificazione ML live `tfidf_logreg_rag_knn_v1`) | Autenticato (cliente per le proprie) |
| **Segnalazioni cliente** | `GET /clienti/segnalazioni` | Cliente (storico proprio con foto allegate) |
| **Manutenzioni** | `GET/POST /veicoli/{id}/manutenzioni` | Operatore,Admin,CEO (lettura) |
| **Trasferimenti** | `GET/POST /veicoli/{id}/trasferimenti`, `PATCH /trasferimenti/{id}/stato` | Operatore,Admin |
| **Dashboard** | `/dashboard/flotta`, `/dashboard/fermi`, `/dashboard/prenotazioni`, `/dashboard/manutenzioni`, `/dashboard/trasferimenti`, `/dashboard/segnalazioni` (`?q=`, `solo_pending`), `/dashboard/sedi`, `/dashboard/operatori`, `/dashboard/comunicazioni` (+ assegnazione), `/dashboard/clienti` | Operatore (solo sede) / Admin / CEO (lettura) |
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
- **Foto**: file con nome random, mai serviti come static files, sempre via API autorizzata. Modalità confermata per la demo: **filesystem locale** (`./uploads:/code/uploads` condiviso tra `api` e `worker`); con backend S3 opzionale (`S3_*`, es. Cloudflare R2) il download passa da un URL firmato a scadenza emesso dopo audit e controllo permessi.
- In `ENVIRONMENT=production` l'API **non parte** se usa chiavi di sviluppo.

---

## Test

```bash
docker build -f api/Dockerfile.test -t buby-rent-api-tests ./api
docker run --rm buby-rent-api-tests                      # 100 test (API, migrazioni, import DAI, upload/audit/retention/FK GDPR, storage S3, ricerca, partizioni, foto-segnalazioni, disponibilità-impegni, lockout, export DAI, verifica email, MFA, ispezioni-foto, proroga, dashboard segnalazioni, classificatore live)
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
`e2e-demo`); le `@stack` sono per prove manuali con stack attivo.

Copertura: autenticazione e permessi per ruolo, sovrapposizioni prenotazioni (concorrenza con `SELECT … FOR UPDATE`), check-in/check-out con danni, comunicazioni per sede, privacy dei log, **upload foto** (MIME, dimensione, path traversal, permessi), **audit senza dati personali**, **retention** (email, clienti, foto), **migrazioni allineate ai modelli**, **import DAI idempotente**.

---

## CI/CD

Pipeline GitHub Actions (`.github/workflows/ci-cd.yml`):

1. **Lint & Test** — Ruff (regole critiche `E9,F63,F7,F82`), pytest (100 test SQLite + migrazioni Alembic), verifica reale su PostgreSQL 16 (`alembic upgrade head`, 22 tabelle, indice GIN FTS, partizionamento `access_log`, `SELECT ... FOR UPDATE`)
2. **Frontend** — Bun (`bun install --frozen-lockfile`), ESLint, TypeScript check (`tsc --noEmit`), Vitest (28 test)
3. **E2E demo** — Playwright `@demo` su Chromium
4. **Build** — immagini multi-stage (`api`, `worker`, `frontend`) su GHCR con cache GHA (per la demo il deploy è confermato in **locale containerizzato**)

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
│   ├── alembic/                  18 migrazioni versionate (0001 → d8e9f0a1b2c3)
│   └── app/
│       ├── main.py               FastAPI, CORS, logging richieste, 13 moduli router (71 operazioni)
│       ├── models.py             22 tabelle (cifratura Fernet + blind index, schema DAI)
│       ├── security.py           bcrypt + JWT HS256 + refresh token Redis (ruolo sempre riletto dal DB)
│       ├── crypto.py, encrypted_types.py, rotate_keys.py
│       ├── availability.py       sovrapposizioni + impegni pianificati + SELECT FOR UPDATE
│       ├── retention.py          CLI retention (logica in services/)
│       ├── services/             logica di business: admin, analytics, audit, classificatore,
│       │                         dashboard, ispezioni, manutenzioni, mfa, partizioni,
│       │                         retention, segnalazioni, storage, tariffe, trasferimenti, uploads
│       ├── routers/              13 moduli endpoint (71 operazioni HTTP)
│       └── tests/                100 test API pytest (16 file di test)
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
- [ ] Deploy cloud con reverse proxy HTTPS, eventuale migrazione foto a S3/Cloudflare R2 e monitoraggio (Prometheus/Grafana) — *evoluzioni future oltre la demo locale containerizzata*
- [x] Test end-to-end browser (Playwright: smoke `@demo` in CI, spec `@stack` manuali)

---

*Progetto Laboratorio Integrato · ITS Academy ICT Piemonte · Team WSA + DAI · Caso 3 Buby Rent*
