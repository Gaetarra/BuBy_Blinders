# AGENTS.md – Buby Rent

Istruzioni per gli agenti che lavorano su questo repository. Il progetto e la documentazione sono in italiano: mantenere nomi di dominio, stati e messaggi in italiano.

Fonti di verità, in ordine: questo file per i vincoli operativi, il codice in `buby-rent/`, `DOCUMENTAZIONE.md` per dominio/API/GDPR, `buby-rent/INTEGRAZIONE-FRONTEND-BACKEND.md` per frontend/API, `buby-rent/README.md` per comandi e stato attuale, `docs/features/` per le singole feature. `.github/copilot-instructions.md` è un riassunto secondario.

## 1. Contesto

- Applicazione di noleggio auto, furgoni ed e-bike su 5 sedi (caso 3 Laboratorio Integrato ITS Academy ICT Piemonte).
- Ruoli: `cliente`, `operatore` (sola la propria sede), `ceo` (vista globale sola lettura), `admin`.
- Dati sintetici, ma trattati come reali: cifratura, GDPR, permessi per ruolo.
- **20 novembre 2026** SAL 1 (analisi, schema dati, contratto API); **demo finale 22 gennaio 2027** (proroga rispetto all'11 gennaio). Il congelamento di schema/contratto non è stato applicato: modifiche possibili su richiesta esplicita, tenendo allineati modelli, migrazioni e documenti.
- Team: WSA (web app in `buby-rent/`) + DAI (analisi dati in `dai/`). WSA non modifica `dai/`.

## 2. Avvio e comandi

I comandi del runtime container si eseguono da `buby-rent/`. **In questo ambiente lo stack gira su podman** (`podman compose` / `podman-compose`, build con `podman build`): i comandi `docker` equivalents funzionano solo con il daemon docker attivo e isolato dallo stack podman (daemon e volumi separati). **Il file `.env` è nella root del repository, non in `buby-rent/`.**

```bash
cd buby-rent
cp -n .env.example ../.env            # poi valorizza chiavi e password
# Sviluppo (hot-reload, Mailpit, pgAdmin, porta API esposta)
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env up --build
# Produzione
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file ../.env up -d --build
docker compose --env-file ../.env down
docker compose --env-file ../.env down -v   # RESET database (cambi schema/chiavi, modifica seed)
docker compose --env-file ../.env exec api python -m app.rotate_keys
docker compose --env-file ../.env logs -f worker
```

- Frontend: `http://localhost:3000`; API/OpenAPI: `http://localhost:8000` e `/docs`; Mailpit: `http://localhost:8025`; pgAdmin (sola lettura): `http://localhost:8080`.
- Ruolo PostgreSQL di sola lettura per pgAdmin creato da `db/init/10-admin-readonly.sh` alla prima inizializzazione volume `pgdata`. Credenziali: `PGADMIN_RO_USER`/`PGADMIN_RO_PASSWORD`; accesso console: `PGADMIN_DEFAULT_EMAIL`/`PGADMIN_DEFAULT_PASSWORD`. Su volume già inizializzato il ruolo non viene ricreato.
- Senza `--env-file ../.env`, Compose cerca `buby-rent/.env` (inesistente) e le variabili restano vuote.
- Le immagini si ricompilano senza toccare il volume. `down -v` serve solo per cambi schema/chiavi, reset o modifica seed.
- Schema gestito da **Alembic** (`buby-rent/api/alembic/`): `docker compose up` esegue `alembic upgrade head` prima dell'API. Dopo modifica modelli: `alembic revision --autogenerate -m "descrizione"`; test `tests/test_migrazioni.py` fallisce se modelli e migrazioni non coincidono. `create_all()` solo nei test.
- Seed non aggiorna righe esistenti: cambiare `ADMIN_PASSWORD`/`OPERATORE_PASSWORD`/`CEO_PASSWORD` in `.env` non cambia password già create (serve reset database).
- `SEED_DATI_MOCK=true` (default dev): crea 40 veicoli mock + clienti/prenotazioni demo. `SEED_DATI_MOCK=false`: solo sedi e utenti; dati reali da `./carica_dati_dai.sh` (150 veicoli, 11.306 prenotazioni, KPI, previsioni).

## 3. Test e verifiche

```bash
# API: pytest con SQLite in memoria (senza PostgreSQL né Mailpit)
docker build -f api/Dockerfile.test -t buby-rent-api-tests ./api
docker run --rm buby-rent-api-tests                    # 85 test totali
docker run --rm buby-rent-api-tests python -m pytest -q tests/test_api.py::test_booking_overlap_returns_conflict

# In alternativa, senza Docker (da buby-rent/api/)
pip install -r requirements-dev.txt && pytest

# Frontend (Bun + Node 22)
cd frontend
bun install --frozen-lockfile
bun run dev           # sviluppo locale (Vite + hot reload)
bun run test          # Vitest
bunx tsc --noEmit     # TypeScript check
bun run lint          # ESLint
bun run test:e2e      # Playwright E2E (@demo senza stack, @stack auto-skip)
```

Non coperti dai test: PostgreSQL reale, `SELECT ... FOR UPDATE` e concorrenza, Docker Compose, worker con Mailpit reale, Supabase reale. Se tocchi queste parti, fai prova manuale e dichiara nel resoconto cosa non hai verificato. Gli E2E Playwright in CI coprono solo lo smoke `@demo`; le spec `@stack` (login contro API reale) restano prove manuali con stack attivo.

## 4. Struttura

```
buby-rent/api/app/
  main.py            bootstrap, CORS, logging richieste, 13 router
  models.py          14 tabelle + costanti stati/ruoli
  schemas.py         contratti Pydantic
  availability.py    unica logica disponibilità veicoli
  deps.py            autenticazione locale + controllo ruoli
  crypto.py / encrypted_types.py / rotate_keys.py
  email_uscita.py    coda email; worker.py la spedisce
  import_csv.py      import CSV standard; import_dai.py import DAI + analytics; seed.py dati demo/utenti
  retention.py       CLI retention; logica in services/retention.py
  services/          logica di business: admin, analytics, audit, dashboard,
                     ispezioni, manutenzioni, segnalazioni, trasferimenti, uploads,
                     storage (S3/filesystem), partizioni, retention
  routers/           auth, veicoli, prenotazioni, segnalazioni, manutenzioni,
                     trasferimenti, trasferimenti_stato, ispezioni, admin,
                     analytics, foto, dashboard, audit  (14 include router, 44 endpoint)
  tests/             85 test (conftest.py, test_api.py, test_migrazioni.py,
                     test_import_dai.py, test_upload_audit_retention.py,
                     test_storage_s3.py, test_ricerca_segnalazioni.py, test_partizioni.py,
                     test_segnalazioni_foto.py, test_disponibilita_impegni.py,
                     test_lockout_login.py, test_export_dai.py,
                     test_verifica_email.py, test_mfa.py,
                     test_ispezioni_foto.py)
buby-rent/frontend/  React 19 + TanStack Start (file-based routes in src/routes/)
  src/lib/api.ts     client API tipizzato
  src/lib/session.ts JWT in memoria (non localStorage)
  src/lib/labels.ts  sedi, stati, ruoli, icone
buby-rent/data/      CSV esempio (veicoli, prenotazioni, segnalazioni)
buby-rent/db/        init ruolo DB sola lettura + config pgAdmin
```

`frontend/src/routeTree.gen.ts` è generato: non modificarlo a mano. Le rotte sono file-based in `src/routes/`; non introdurre convenzioni Next.js/Remix.

`IDEE.md` in root raccoglie idee aperte: elenco leggero, non documentazione di dominio. Priorità nel backlog (§ 9).

## 5. Regole non negoziabili

1. **Dati personali cifrati a livello applicativo.** Usa `StringaCifrata` (`encrypted_types.py`). Se il campo va cercato o reso unico, aggiungi colonna `*_idx` con `blind_index()` ricalcolata in `@validates` (vedi `Cliente`, `Utente`). Mai `==` o ricerche SQL su campo cifrato.
2. **Scritture solo tramite modelli SQLAlchemy.** Niente `INSERT`/`UPDATE` SQL puro né `bulk_insert_mappings` su tabelle con campi cifrati: aggirano la cifratura.
3. **Niente dati personali nei log, errori o test con dati reali.** Middleware registra solo metodo, path senza query, status, durata, tipo errore. Non aggiungere body, header auth, messaggi eccezione.
4. **Ogni endpoint dichiara chi può usarlo** con `Depends(utente_corrente)` o `Depends(richiedi_ruoli(...))`. Pubblici pochi e intenzionali: `/health`, `/auth/register`, `/auth/login`, `/veicoli/disponibili`. Ruolo letto da database, mai da token. Senza permesso → `403`; risorsa non visibile → `404` per non rivelarne l'esistenza.
5. **Disponibilità solo in `availability.py`.** Non duplicare sovrapposizione (`inizio_A < fine_B` e `fine_A > inizio_B`). Creazione prenotazione mantiene `with_for_update()` per evitare doppie prenotazioni.
6. **Email non si spediscono dalle richieste.** Chiama `accoda_email` (`email_uscita.py`) **prima del commit**, stessa transazione; il worker invia dopo. Non inviare direttamente da handler.
7. **Input libero non fidato.** Testi segnalazioni, note, comunicazioni non devono far scattare azioni (annullamenti, rimborsi, cambi stato), nemmeno se letti da IA.
8. **Non introdurre altra infrastruttura** (k3s, microservizi, altri linguaggi/dipendenze) senza ragione concreta. Stack: FastAPI + PostgreSQL + Compose + React/TanStack.
9. **Attenzione ai testi liberi non ancora cifrati:** `Segnalazione.testo`, `Ispezione.note`, `Manutenzione.descrizione`, `Trasferimento.note` sono `String`, non `StringaCifrata`. Non assumere protetti; se aggiungi dati personali, cifrali e gestisci export/cancellazione.
10. **Ruotare chiavi:** `rotate_keys.CAMPI_CIFRATI` copre `Cliente` (nome, email) e `Utente` (email). `ComunicazioneInterna.testo` e `EmailDaInviare` (destinatario, oggetto, corpo) sono cifrati ma **non** in `CAMPI_CIFRATI`. Aggiungi ogni nuovo campo cifrato a `CAMPI_CIFRATI`.
11. **JWT con Redis:** Access token (HS256, 15-30 min) con claim `jti`; Refresh token (opaco, 30 giorni) salvato in Redis `refresh:{utente_id}:{token}` con TTL; Blacklist access token in Redis `blacklist:{jti}` con TTL = tempo residuo. Login salva refresh token, `/refresh` lo ruota, `/logout` revoca tutti i refresh token dell'utente e mette l'access token in blacklist. Verifica blacklist in `deps.py` ad ogni richiesta. Chiave Redis in `REDIS_URL`.

## 6. Autenticazione e ruoli

- **Niente Supabase.** L'autenticazione Supabase è stata rimossa (migrazione `0002_rimuovi_tabella_identita_supabase`). L'API usa JWT locale HS256 (`security.py`) con ruolo **sempre riletto dal database**. Access token breve (15-30 min), refresh token in Redis (30 gg), blacklist per revoca immediata.
- `ceo` sola lettura; `admin` deve indicare `sede_id` nelle viste globali; `operatore` sempre limitato alla propria sede lato server (filtro frontend non è sicurezza).
- **Admin accede al DB solo in sola lettura** via pgAdmin e ruolo `PGADMIN_RO_USER` (solo `SELECT`). Nessuna credenziale superuser, niente scritture SQL; modifiche dati passano da API che applicano cifratura e permessi. Non allargare permessi senza richiesta esplicita.
- **Comunicazioni interne:** operatori, admin, CEO vedono scheda. Operatore: propria sede + note non smistate, crea note per propria sede, prende in carico. Admin: crea e assegna a qualsiasi operatore. CEO: sola lettura. Filtro per sede mantenuto lato API.

## 7. Convenzioni

- Dominio, tabelle, campi, stati, messaggi in italiano; solo infrastruttura segue nomi inglesi librerie.
- Usa costanti `models.py` (`STATI_VEICOLO`, `STATI_PRENOTAZIONE`, `RUOLI`, `TIPI_VEICOLO`, `STATI_MANUTENZIONE`, `STATI_TRASFERIMENTO`, `STATI_SEGNALAZIONE`, `CATEGORIE_SEGNALAZIONE`) e validale negli schemi Pydantic.
- Datetime senza fuso orario, in UTC.
- Codici HTTP: `401` non autenticato, `403` ruolo insufficiente, `404` non trovato/non visibile, `409` conflitto, `422` dati non validi.
- Aggiorna nello stesso intervento `DOCUMENTAZIONE.md` (tabella API, modello dati), `README.md` e `.env.example` quando cambiano setup o comportamento.
- Per modifiche a schema, query o migrazioni consulta `.agents/skills/supabase-postgres-best-practices/SKILL.md`.
- Frontend collegato a Lovable: non riscrivere storia pubblicata (force push, rebase/amend commit pushati) e non modificare file generati o `supabase/migrations/`. Vedi `buby-rent/frontend/AGENTS.md`.

## 8. Trappole verificate

- `rotate_keys.CAMPI_CIFRATI` copre solo `Cliente` e `Utente`; `ComunicazioneInterna.testo` e campi `EmailDaInviare` cifrati ma non ricifrati dalla rotazione. Aggiungi ogni nuovo campo cifrato a `CAMPI_CIFRATI`.
- `seed.py` crea 5 sedi DAI (Torino Lingotto, Alba, Bardonecchia, Stresa, Casale Monferrato), utenti demo e, se `SEED_DATI_MOCK` non `false`, 40 veicoli mock + clienti/prenotazioni. Con `SEED_DATI_MOCK=false` dati da `python -m app.import_dai /dai` (150 veicoli, 11.306 prenotazioni, KPI, previsioni).
- Import CSV ordine: `veicoli` → `prenotazioni` → `segnalazioni` (righe successive cercano targhe/email già presenti). Analytics opzionale con `--analytics`.
- `logs/api.log` è gitignorato e montato in Compose; non committarlo e non usarlo per dati personali.
- Worker non crea dati demo: seed avviene all'avvio API.
- `operazioni.py` **non esiste più**: logica spostata in `services/` (dashboard, ispezioni, manutenzioni, segnalazioni, trasferimenti, uploads, retention, admin, analytics, audit).
- E-bike non hanno targa: usano `codice_asset` come `targa` nell'import.
- La full-text search (`?q=` sulle segnalazioni, migrazione `c3f8`) dipende da `Segnalazione.testo` in chiaro: se un giorno il campo venisse cifrato con `StringaCifrata`, indice GIN e ricerca si rompono (anche il fallback ILIKE). Ricontattare la decisione prima di cifrarlo.
- Sprint 1 (roadmap scalabilità): gli endpoint di sola lettura usano `get_db_read` (replica se `DATABASE_READ_URL` è impostata). **Non** spostare su `get_db_read` `availability.py` né endpoint che scrivono o usano `SELECT ... FOR UPDATE`: su una replica il lock è un no-op e riaprirebbe le doppie prenotazioni. Le migrazioni usano `DATABASE_URL_DIRECT` (primario), mai PgBouncer.
- Sprint 2: su PostgreSQL `access_log` è partizionata per mese con PK `(id, creato_il)` (migrazione `d4e5`, solo PG); i modelli tengono `id` come PK singola per l'autoincremento su SQLite: divergenza voluta e documentata. Le migrazioni su `access_log` sono no-op su SQLite.
- `package-lock.json` non esiste nel frontend: usa `bun.lock` (Bun).

## 9. Backlog (priorità)

1. ~~Gestione utenti da parte dell'admin~~ Fatta (2026-12-15): UI in dashboard (creazione operatori, cambio ruolo senza reset password, sede, eliminazione) + PUT con password opzionale.
2. ~~Includere manutenzioni e trasferimenti pianificati nel calcolo disponibilità~~ Fatto (2026-12-15, `availability.ha_impegni_pianificati`); upload/conservazione sicura foto già fatto (Sprint 3).
3. Import previsioni/KPI team DAI secondo contratto dati; pseudonimizzazione dati consegnati.
4. Ampliare copertura test (PostgreSQL reale, concorrenza, worker/Mailpit, E2E Playwright).
5. ~~Completare area cliente e flussi operatore nel frontend React~~ Fatto (2026-12-15): area cliente completa (login/registrazione, veicoli, prenotazione, storico con annullamento, wizard segnalazioni con foto); operatività sede in dashboard (check-in/check-out con ispezione, foto, danni).
6. ~~Retention, audit nominativo accessi, verifica email, lettore IMAP/provider al posto di Mailpit~~ Retention, audit e verifica email fatti (2026-12-15). Provider SMTP in produzione = solo configurazione (`SMTP_*`/`MAIL_FROM` già wired nel worker, free tier + DPA): Mailpit resta lo strumento di dev/demo (offline e riproducibile, UI `:8025`). Il lettore IMAP in entrata è fuori scope salvo requisito di prodotto esplicito.
7. ~~MFA per operatori/admin, refresh token, blocco dopo tentativi falliti~~ Fatto (2026-12-15): TOTP + recovery code monouso per operatore/admin/CEO (segreto cifrato, in `CAMPI_CIFRATI`), refresh token in Redis, blocco 5 tentativi → 423 per 15 min.
8. Deploy cloud con reverse proxy HTTPS e monitoraggio (Prometheus/Grafana).

## 10. Definition of done

I test passano; ogni nuovo endpoint ha autenticazione e test di permesso; ogni nuovo campo personale è cifrato e incluso in export, cancellazione e rotazione; nessun dato personale nei log; documentazione aggiornata (`DOCUMENTAZIONE.md`, `README.md`, `.env.example`); nel resoconto dichiari cosa hai verificato e cosa no (PostgreSQL reale, Docker Compose, Mailpit reale).