# Buby Rent

Applicazione web per noleggio di auto, furgoni ed e-bike (Laboratorio Integrato ITS, caso 3).

Stack: FastAPI, PostgreSQL, Docker Compose e frontend React/TanStack generato con Lovable, compilato e servito con Nitro su Node.js.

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

```bash
cp -n .env.example ../.env
# Imposta i valori reali richiesti nel file ../.env.
docker compose --env-file ../.env up --build
```

- Frontend React: http://localhost:3000
- API: http://localhost:8000 (documentazione interattiva su /docs)
- Health check: http://localhost:8000/health
- Mailpit: http://localhost:8025
- pgAdmin (PostgreSQL, sola lettura): http://localhost:8080

Le conferme delle prenotazioni vengono accodate dal backend e spedite dal
worker tramite Mailpit. Il worker è un servizio separato del compose e non
blocca le richieste API se il server SMTP non è disponibile.

Le date mostrate al cliente, all'operatore e nelle email usano il formato
italiano leggibile `GG/MM/AAAA alle HH:MM`; le API continuano a usare ISO 8601.

La dashboard include anche le comunicazioni interne: le note sono cifrate,
non vengono esposte nell'area cliente e possono essere collegate a un veicolo,
assegnate a un operatore e smistate per sede. L'operatore vede le note della
propria sede e quelle ancora non smistate, può crearne e prenderle in carico;
l'admin crea, assegna e vede tutto; il CEO consulta in sola lettura.

La documentazione separata delle feature è disponibile in
[`../docs/features/`](../docs/features/README.md). Le idee di chiunque lavori al
progetto si annotano in [`../IDEE.md`](../IDEE.md).

Per importare i CSV di esempio, eseguire nell'ordine:

```bash
docker compose exec api python -m app.import_csv veicoli /data/esempio_veicoli.csv
docker compose exec api python -m app.import_csv prenotazioni /data/esempio_prenotazioni.csv
docker compose exec api python -m app.import_csv segnalazioni /data/esempio_segnalazioni.csv
```

### Dati del team DAI

I dataset puliti del team DAI (`dai/export_app/`) coprono il periodo 01/11/2025 – 10/11/2026 sulle 5 sedi allineate:
1. **Torino Lingotto** (Torino)
2. **Alba** (Alba)
3. **Bardonecchia** (Bardonecchia)
4. **Stresa** (Stresa)
5. **Casale Monferrato** (Casale Monferrato)

I file sono montati in sola lettura in `/dai` nel container API.

#### Procedura rapida (script automatico)

È disponibile lo script `carica_dati_dai.sh` (eseguibile sia dalla root che da `buby-rent/`):

```bash
# Esecuzione dalla root del repository:
./carica_dati_dai.sh

# Oppure da buby-rent/:
cd buby-rent
./carica_dati_dai.sh

# Per importare anche le segnalazioni (classificate provvisoriamente come guasto):
./carica_dati_dai.sh --segnalazioni
```

Lo script si occupa di:
1. Impostare `SEED_DATI_MOCK=false` in `../.env` (creando il file da `.env.example` se assente);
2. Resettare il volume PostgreSQL con `down -v` (pulizia dati precedenti);
3. Avviare i container con il seed pulito (le 5 sedi e gli account demo, senza flotta fittizia);
4. Attendere che l'API sia pronta (`/health`);
5. Eseguire l'importatore `python -m app.import_dai /dai`;
6. Verificare e stampare a video i volumi effettivi caricati nel database.

#### Procedura manuale passo-passo

Se preferisci eseguire i comandi manualmente:

```bash
# 1. Nel file .env (nella root del repository) imposta:
SEED_DATI_MOCK=false

# 2. Da buby-rent/, ricrea il database cancellando i volumi attuali:
docker compose --env-file ../.env down -v

# 3. Avvia i servizi:
docker compose --env-file ../.env up -d --build

# 4. Importa veicoli e prenotazioni reali DAI:
docker compose --env-file ../.env exec api python -m app.import_dai /dai
```

#### Risultati attesi e verifica dei volumi

- **5 sedi**: Torino Lingotto (22 veicoli), Alba (11 veicoli), Stresa (11 veicoli), Bardonecchia (10 veicoli), Casale Monferrato (10 veicoli).
- **64 veicoli** totali (36 auto, 18 e-bike, 10 furgoni).
- **4.905 prenotazioni**:
  - **4.460** concluse
  - **424** annullate
  - **21** in corso (attive nel periodo corrente di novembre 2026, con veicolo marcato `noleggiato`)
- **1.442 clienti** unici con anagrafica cifrata (GDPR-compliant).
- **0 conflitti di sovrapposizione** e 0 errori di data/targa.

L'import è completamente idempotente e rilanciabile: le righe già presenti vengono saltate.

Le segnalazioni sono escluse per impostazione predefinita finché la componente AI non ne compila la `categoria`; per importarle comunque, aggiungere il flag `--segnalazioni`.

#### Verifica nella Dashboard (frontend React)

Accedi a `http://localhost:3000`:
- **Vista CEO** (`buby@buby.it` / `buby12345`):
  - Selettore sede: visualizzazione globale "Tutte le sedi" oppure filtro per singola sede.
  - KPI flotta: 64 veicoli totali, 21 prenotazioni attive.
  - Grafico "Domanda prevista per sede" con le 5 sedi DAI.
  - Tabella prenotazioni attive e tabella flotta con filtro di ricerca per targa, tipo o sede.
- **Vista Operatore** (es. `operatore.lingotto@buby.it`, `operatore.alba@buby.it`, ecc.):
  - Dashboard pre-filtrata e confinata esclusivamente alla propria sede (lato server).
  - Torino Lingotto: 22 veicoli, 6 prenotazioni attive.
  - Alba: 11 veicoli, 4 prenotazioni attive.
  - Bardonecchia: 10 veicoli, 4 prenotazioni attive.
  - Casale Monferrato: 10 veicoli, 4 prenotazioni attive.
  - Stresa: 11 veicoli, 3 prenotazioni attive.
- **Vista Admin** (`admin@buby.it` / `admin12345`):
  - Può selezionare qualsiasi sede dal menu a tendina e gestire la flotta di ciascuna sede.

Se usi Podman, `carica_dati_dai.sh` rileva automaticamente `podman compose` o `podman-compose`.

- Log API: `buby-rent/logs/api.log` (rotazione automatica a 10 MB, conserva 5 file)

All'avvio le tabelle vengono create e caricano i dati demo sulle 5 sedi di Torino Lingotto, Alba, Bardonecchia, Stresa e Casale Monferrato (le stesse dei dati DAI). Con `SEED_DATI_MOCK=false` il seed crea solo sedi e utenti e i dati arrivano dall'import (vedi sotto).

Genera una `SECRET_KEY` vera per firmare i token:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## Autenticazione

Login con `POST /auth/login` (campi `username` = email e `password`), che restituisce un token JWT da inviare nell'header `Authorization: Bearer <token>`. Su `/docs` usa il pulsante Authorize.

Utenti di prova (cambia le password in `.env`):

| Ruolo | Email | Password |
| --- | --- | --- |
| admin | admin@buby.it | admin12345 |
| operatore (sede 1, Torino Lingotto) | operatore@buby.it | operatore12345 |
| operatore Torino Lingotto | operatore.lingotto@buby.it | operatore12345 |
| operatore Alba | operatore.alba@buby.it | operatore12345 |
| operatore Bardonecchia | operatore.bardonecchia@buby.it | operatore12345 |
| operatore Stresa | operatore.stresa@buby.it | operatore12345 |
| operatore Casale Monferrato | operatore.casale-monferrato@buby.it | operatore12345 |
| CEO (tutte le sedi, sola lettura) | buby@buby.it | buby12345 |

I clienti si registrano con `POST /auth/register` (serve `accetta_privacy: true`).

## Accesso al database con pgAdmin

L'admin può consultare PostgreSQL dalla console web pgAdmin su
http://localhost:8080, con le credenziali `PGADMIN_DEFAULT_EMAIL` /
`PGADMIN_DEFAULT_PASSWORD` del file env. Il server è già configurato
(`db/pgadmin/servers.json`): al primo collegamento pgAdmin chiede la password
del ruolo, cioè `PGADMIN_RO_PASSWORD`.

Il ruolo `PGADMIN_RO_USER` (default `buby_admin_ro`) ha solo `SELECT` su schema
e tabelle, più i privilegi predefiniti per le tabelle future. Non può scrivere:
le modifiche passano dalle API, che applicano cifratura e controllo ruoli.
Lo script `db/init/10-admin-readonly.sh` viene eseguito dal container `db` alla
prima inizializzazione del volume `pgdata`; su un volume già inizializzato il
ruolo resta quello creato la prima volta, quindi per cambiare
`PGADMIN_RO_PASSWORD` serve un `ALTER ROLE` manuale o un reset del volume.
Restano validi i limiti dell'accesso diretto: i campi personali sono cifrati a
livello applicativo, quindi in pgAdmin si vedono come testo cifrato, e i blind
index non sono leggibili come email in chiaro.

Se cambi `POSTGRES_DB` o `PGADMIN_RO_USER`, aggiorna anche
`db/pgadmin/servers.json`. In produzione cambia le password di default e non
esporre la porta 8080 pubblicamente.

## Collegamento frontend/API e Supabase Auth

Il frontend usa gli endpoint FastAPI per login, profilo, prenotazioni, dashboard e aggiornamento dello stato dei veicoli. In Compose `VITE_API_URL` predefinito è `http://localhost:8000`; l'API consente l'origine frontend locale `http://localhost:3000` tramite CORS.

Per abilitare l'accesso Supabase, imposta `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY` nel file env passato a Compose (`../.env` nell'esempio sopra), quindi ricostruisci i servizi:

```bash
docker compose --env-file ../.env up --build -d
```

La chiave publishable è inserita nel bundle browser ed è pubblica per definizione: non usare mai una secret/service-role key. Con `SUPABASE_URL` configurato, il frontend autentica con Supabase, collega la sessione a `POST /auth/supabase/provision` e invia il JWT Supabase alle rotte API; login e registrazione locali vengono disattivati dal backend. Senza configurazione Supabase, resta disponibile il login locale FastAPI. Il JWT resta in memoria nel browser, non in `localStorage`.

Per collegare un admin/operatore esistente, crea in Supabase un utente con la stessa email verificata dell'account applicativo già provisionato. Un nuovo profilo cliente richiede nome e consenso privacy: il flusso di registrazione frontend non è ancora implementato.

Per usare Lovable al di fuori della rete locale, configura `VITE_API_URL` con l'URL pubblico HTTPS dell'API e aggiungi l'origine esatta del frontend a `CORS_ORIGINS`. Se il frontend è compilato con Supabase, imposta `VITE_SUPABASE_URL` e `VITE_SUPABASE_PUBLISHABLE_KEY` nell'ambiente di build Lovable; non inserire segreti nel bundle.

## Protezione dei dati

Nome ed email dei clienti e l'email di login sono cifrati nel database (Fernet). La ricerca dell'email usa un'impronta HMAC con chiave separata. Le password sono hash bcrypt.

Imposta in `.env` chiavi vere (comandi in `.env.example`) e fanne un backup separato dal database: senza chiavi i dati non si recuperano. Se aggiorni da una versione precedente: `docker compose down -v`.

Endpoint GDPR: `GET /auth/me/dati` (esporta i propri dati), `PATCH /auth/me` (rettifica), `DELETE /auth/me` (cancella e anonimizza). Dettagli e checklist in `DOCUMENTAZIONE.md`, sezione 8.

## Funzioni operative

Gli operatori possono usare la dashboard per sede per filtrare la flotta e le prenotazioni attive, registrare check-in/check-out con i dati d'ispezione, e gestire segnalazioni, manutenzioni e trasferimenti. Gli operatori vedono solo la propria sede; gli admin selezionano la sede.

Il campo foto delle ispezioni accetta attualmente un URL. L'upload e la conservazione dei file non sono ancora implementati. API e codici di risposta sono descritti in `../DOCUMENTAZIONE.md`, sezione 9.

## Test API

I test usano un database SQLite temporaneo e dati fittizi, senza toccare il database di sviluppo:

```bash
cd buby-rent
docker build -f api/Dockerfile.test -t buby-rent-api-tests ./api
docker run --rm buby-rent-api-tests
```

Per eseguire un singolo test:

```bash
docker run --rm buby-rent-api-tests python -m pytest -q tests/test_api.py::test_booking_overlap_returns_conflict
```

I test coprono login e autorizzazioni, verifica e provisioning Supabase, collegamento/cancellazione account, privacy dei log, prenotazioni/sovrapposizioni, dashboard per sede e check-in/check-out.

Il frontend ha test Vitest e controllo TypeScript. Per eseguirli senza installare Bun sul computer:

```bash
docker run --rm \
  --volume "$PWD/frontend:/app" \
  --volume /app/node_modules \
  --workdir /app \
  oven/bun:1-alpine \
  sh -c 'bun install --frozen-lockfile && bun run test && bunx tsc --noEmit'
```

## Log delle richieste API

Ogni richiesta API produce una riga in `logs/api.log` con ID richiesta, metodo, percorso (senza query string), status HTTP, durata e tipo di errore non gestito se presente. Le risposte 4xx sono registrate come warning e le 5xx come errori. Il log è persistente sul filesystem del progetto, ruota a 10 MB e mantiene cinque file precedenti.

Per correlare una risposta del browser con il log, usa l'header `X-Request-ID`. Per evitare di esporre dati personali o credenziali, i log non includono body, header di autenticazione, query string o dettagli delle eccezioni.

Per seguire il log mentre l'applicazione è in esecuzione:

```bash
tail -f logs/api.log
```

## Struttura

```
api/app/main.py            avvio, CORS, router
api/app/models.py          tabelle e stati
api/app/availability.py    logica di disponibilita (sovrapposizione periodi)
api/app/operazioni.py      dashboard flotta, ispezioni e operazioni di sede
api/app/security.py        hash password (bcrypt) e token JWT
api/app/deps.py            utente corrente e controllo dei ruoli
api/app/crypto.py          cifratura Fernet e impronta HMAC
api/app/encrypted_types.py colonna SQLAlchemy cifrata
api/app/rotate_keys.py     rotazione delle chiavi
api/app/routers/           endpoint auth, veicoli e prenotazioni
api/app/seed.py            dati mock
frontend/src/               frontend React/TanStack con dashboard, login e client API
frontend/public/legacy.html interfaccia HTML precedente conservata
```

## Da fare

- Upload sicuro delle foto e verifica temporale di manutenzioni/trasferimenti nella disponibilita
- Import dei dati del team DAI secondo il contratto dati
- Migrazioni con Alembic e ampliamento della copertura dei test
- Frontend React e completamento dell'area cliente
