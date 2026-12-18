# Demo finale · Buby Rent

Guida alla presentazione finale del Project Work (ITS Academy ICT Piemonte · **22 gennaio 2027**).
Durata suggerita: **15–20 minuti** + Q&A. Il backend deve essere avviato e popolato con i dati DAI.

---

## 1. Preparazione (il giorno prima o la mattina stessa)

**Modalità confermata per la demo finale:** **deploy locale containerizzato** (Docker/Podman Compose) con **storage foto su filesystem locale** (`UPLOAD_DIR=/code/uploads` montato su `./uploads` in `api` e `worker`, lasciando `S3_ENDPOINT=` vuoto in `../.env`).

```bash
cd buby-rent

# 1. Verifica variabili d'ambiente: cambia le password di default prima della demo
#    (ADMIN_PASSWORD, OPERATORE_PASSWORD, CEO_PASSWORD, PGADMIN_DEFAULT_PASSWORD, PGADMIN_RO_PASSWORD)
#    e lascia S3_ENDPOINT vuoto per usare ./uploads su filesystem locale.
#    Nota sicurezza: non committare ../.env e verificare che sia ignorato in .gitignore.

# 2. Ricostruisci e parti da un database pulito con i dati reali DAI
#    (down -v è necessario dopo aver ruotato le password di seed in ../.env)
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env down -v
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env up -d --build
#    → alembic upgrade head esegue tutte le 18 migrazioni automaticamente (22 tabelle)

# 3. Carica i dati reali del team DAI (5 sedi, 150 veicoli, 38 tariffe 2025–2027,
#    11.306 prenotazioni, 1.864 manutenzioni, 3.439 segnalazioni classificate,
#    3.439 classificazioni ML, KPI mensili, previsioni domanda e prezzo)
./carica_dati_dai.sh --analytics

# 4. Verifiche pre-demo sullo stack reale
curl -s http://localhost:8000/health                      # {"status":"ok"}
docker compose --env-file ../.env exec api alembic current         # d8e9f0a1b2c3 (head)
docker build -f api/Dockerfile.test -t buby-rent-api-tests ./api
docker run --rm -v "$(pwd)/../dai:/dai:ro" buby-rent-api-tests     # 100 test API
```

**Checklist verifiche manuali su stack containerizzato (prima della presentazione):**
- **Foto su filesystem locale:** carica una foto dal wizard `/clienti/segnalazioni` o dal check-in, verifica il file UUID in `buby-rent/uploads/` e che sia visibile anche nel container `worker` (`docker compose --env-file ../.env exec worker ls /code/uploads`).
- **PostgreSQL 16 (concorrenza e full-text):** verifica una doppia richiesta simultanea di `POST /prenotazioni` o `POST /prenotazioni/{id}/proroga` sullo stesso veicolo (`201`/`200` + `409` via `SELECT ... FOR UPDATE`) e una ricerca `?q=` su `/dashboard/segnalazioni` (indice GIN italiano).
- **Worker + Mailpit:** registra un cliente o conferma/proroga una prenotazione e verifica la consegna email su `http://localhost:8025` (entro `POLL_SECONDS`).
- **Playwright E2E (`@demo` + `@stack`):**
  ```bash
  cd frontend
  E2E_BASE_URL=http://localhost:3000 E2E_API_URL=http://localhost:8000 \
    E2E_ADMIN_EMAIL=admin@buby.it E2E_ADMIN_PASSWORD="<password-ruotata>" \
    bun run test:e2e
  ```

**Checklist proiettore:** http://localhost:3000 (frontend), http://localhost:8000/docs (OpenAPI) e http://localhost:8025 (Mailpit) aperti in tab separati.

---

## 2. Racconto (slide 1–3) · ~3 min

1. **Il problema**: flotta dispersa su 5 sedi, prenotazioni su carta/CSV, segnalazioni libere in email e WhatsApp, prezzi statici.
2. **La soluzione**: un'unica piattaforma — il cliente prenota con **tariffe reali DAI 2025–2027** (con override dinamico da `previsioni_prezzo.csv` sulla finestra previsiva ML), può annullare o **prorogare** il noleggio e aprire segnalazioni con foto; l'operatore gestisce flotta, check-in/check-out, manutenzioni, trasferimenti, **segnalazioni con ricerca full-text e validazione ML** e **comunicazioni interne**; il CEO monitora i **KPI economici (ricavi, utilizzo flotta, fermi, rating)** e le **previsioni domanda (`ridge_v1`)**.
3. **L'architettura**: FastAPI + PostgreSQL 16 (schema versionato con Alembic, 22 tabelle) + Redis 7, React/TanStack, deploy locale containerizzato con Docker/Podman Compose e foto su filesystem locale (`./uploads`), pipeline CI/CD su GitHub Actions. **Privacy by design**: cifratura applicativa Fernet + blind index, minimizzazione, audit, retention.

---

## 3. Demo · ~12 min

### 3.1 Area clienti — ricerca, prenotazione e proroga (5 min)

Accedi come cliente di demo: crea un account nuovo o usa uno registrato.

| Passo | Cosa mostrare | Cosa sottolineare |
|---|---|---|
| `/clienti/login` | Registrazione nuovo cliente (nome, tipo, consenso privacy) | **GDPR**: consenso esplicito salvato con versione informativa + verifica email accodata al worker |
| `/clienti/veicoli` | Scegli sede (Torino Lingotto), date, filtro categoria "auto" | Solo mezzi **realmente disponibili** nel periodo (no sovrapposizioni prenotazioni, manutenzioni o trasferimenti) |
| card risultati | Prezzo giornaliero e settimanale per modello (con immagini a cascata) | I prezzi arrivano dal **listino reale DAI (`tariffe.csv`, 38 fasce 2025–2027)**; per date nella finestra previsiva ML (`2026-11-09`–`2026-12-06`) si applica dinamicamente `previsioni_prezzo.csv` (`ridge_pricing_v1`) con badge e confidence score |
| `/clienti/prenotazione` | Riepilogo prezzi, extra (assistenza stradale, km illimitati), conferma | Trasparenza del prezzo + cauzione + email di conferma accodata |
| `/clienti/prenotazioni` | Prenotazione attiva: **Proroga** (controllo disponibilità con lock) e **Annulla** | Controllo conflitti su prenotazioni e manutenzioni/trasferimenti in `availability.py`; storico separato |
| `/clienti/segnalazioni` | Wizard: veicolo → categoria/urgenza → descrizione + foto | **Upload sicuro**: MIME validato, 5 MB, accesso solo autorizzato |

### 3.2 Area operatore — gestione flotta, segnalazioni ML e comunicazioni (4 min)

Esci, accedi come **operatore di Torino Lingotto**: `operatore.lingotto@buby.it` (con la `OPERATORE_PASSWORD` configurata in `../.env`).

| Passo | Cosa mostrare | Cosa sottolineare |
|---|---|---|
| Dashboard & Flotta | KPI flotta e **KPI economici DAI della propria sede** (confinati lato server) + cambio stato veicolo | RBAC: il DB conferma ruolo e sede a ogni richiesta |
| Prenotazioni & Fermi | Check-in/check-out con ispezione e foto; fermi prioritari ordinati per urgenza | Riduzione tempi di fermo (obiettivo del caso) |
| Segnalazioni & ML | Ricerca testuale `?q=` (full-text PostgreSQL GIN), filtro *"Solo da validare ML"* e pulsante **Valida** | Integrazione NLP reale (`tfidf_logreg_v1`, 3.439 segnalazioni); nessuna azione automatica sul testo libero |
| Comunicazioni interne | Creazione nota cifrata e pulsante **Prendi in carico** / assegnazione | Note cifrate (`StringaCifrata`), scope sede lato server |

### 3.3 Vista CEO — KPI economici e previsioni (3 min)

Esci, accedi come CEO: `buby@buby.it` (con la `CEO_PASSWORD` configurata in `../.env`).

| Passo | Cosa mostrare | Cosa sottolineare |
|---|---|---|
| Card KPI DAI | **Ricavi, Utilizzo flotta (%), giorni fermo, noleggi, valutazione media** per le 5 sedi | Dati **reali** del team DAI (`kpi_sede_mese.csv`), contratto documentato in `docs/CONTRATTO-DATI.md` |
| Grafico "Domanda prevista" | Serie settimanali per sede dal modello `ridge_v1` (WAPE sede 12,5%) | Base per ribilanciamento sedi e pricing dinamico (`ridge_pricing_v1`) |
| Selettore sedi | Passa da una sede a "Tutte le sedi" | CEO in **sola lettura** anche su segnalazioni e comunicazioni; admin può operare |

### 3.4 Privacy e robustezza (bonus, ~2 min)

Su http://localhost:8000/docs (Authorize con il token CEO/admin):

| Passo | Cosa mostrare |
|---|---|
| `GET /admin/audit` | Audit nominativo: chi ha esportato/rettificato/cancellato, **senza mai scrivere i dati personali nel log** |
| `GET /auth/me/dati` (come cliente) | Export completo dei propri dati (artt. 15 e 20) |
| `DELETE /auth/me` (cliente di test) | Cancellazione con anonimizzazione; le prenotazioni restano dispositive (art. 17.3.b) |
| `python -m app.retention` (terminale) | Retention: clienti inattivi anonimizzati, email/audit ruotati |
| DB in pgAdmin (`localhost:8080`, read-only) | Nome/email dei clienti **cifrati** in tabella; solo `email_idx` è consultabile |

---

## 4. Chiusura (slide 4) · ~2 min

- **Numeri**: 71 operazioni API, 22 tabelle, 18 migrazioni Alembic, 94 test API pytest + 28 test Vitest + Playwright E2E `@demo`, Compose modulare locale containerizzato (con foto su filesystem locale `./uploads`), CI/CD su GitHub Actions.
- **Metodo**: sviluppo per fasi, contratto dati unificato (`docs/CONTRATTO-DATI.md`), dizionario dati (`dai/DIZIONARIO_DATI.md`) e report dei risultati DAI (`dai/REPORT_RISULTATI.md`).
- **Sviluppi futuri**: attivazione provider SMTP esterno con DPA (solo configurazione `SMTP_*`), passaggio opzionale a storage S3/Cloudflare R2 (`S3_*`), deploy cloud con reverse proxy HTTPS e monitoraggio Prometheus/Grafana, eventuale attivazione RAG + LLM previa approvazione cliente (`LLM_API_KEY`).

---

## 5. Piano B (se qualcosa si rompe davanti al cliente)

| Problema | Soluzione rapida |
|---|---|
| Frontend non parte | Mostra `/docs` (OpenAPI) e guida la demo via curl con i comandi in `README.md` |
| Dati DAI non caricati | `SEED_DATI_MOCK=true` in `.env` + `docker compose up -d` → dati demo coerenti |
| Rete assente per login | Tutto gira in locale: nessuna dipendenza esterna se SMTP resta su Mailpit |
| Dove finiscono le email di conferma? | Demo: Mailpit (UI `:8025`). In produzione lo stesso codice punta a un provider SMTP con SPF/DKIM/DMARC e DPA (config `SMTP_*`, zero modifiche) |
| Utenti non accettano credenziali | Cambia password con `docker compose exec api python -c` o ricrea il DB (`down -v`) |

**Regola d'oro**: la demo usa solo dati fittizi/DAI — nessun dato personale reale.
