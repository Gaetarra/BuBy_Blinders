# Verifica dei requisiti della consegna

**Data aggiornamento:** 17 dicembre 2026 *(prima fotografia: 23 novembre 2026)*  
**Demo finale:** 22 gennaio 2027 (proroga rispetto all'11/01/2027)  
**Modalità confermate per la demo:** deploy **locale containerizzato** (Docker/Podman Compose) e **storage foto su filesystem locale** (`./uploads:/code/uploads` condiviso tra `api` e `worker`, `S3_ENDPOINT=` vuoto).  
**Fonti:** `Consegna progetto informazioni.md`, `AGENTS.md`, `DOCUMENTAZIONE.md`, `docs/CONTRATTO-DATI.md`, `dai/DIZIONARIO_DATI.md`, `dai/REPORT_RISULTATI.md`, `dai/README.md`, codice in `buby-rent/` e `dai/`.

## Metodo

1. Riesame di tutti i requisiti della traccia (Caso 3 – Buby Rent) rispetto alla fotografia iniziale del 23/11/2026.
2. Verifica automatizzata su codice, notebook eseguiti, contratti e configurazioni:
   - esecuzione end-to-end dei notebook DAI `04`–`07` con rigenerazione di tutti i CSV in `dai/export_app/`, `dai/kpi/` e `dai/modelli/`;
   - avvio live completo dello stack containerizzato su Podman tramite `./carica_dati_dai.sh --analytics` (7 container attivi: `db`, `redis`, `mailpit`, `pgadmin`, `api`, `worker`, `frontend`) e import reale su PostgreSQL 16 con **0 scarti** su tutti i 9 dataset DAI;
   - verifiche live su PostgreSQL 16 (`alembic current` su `d8e9f0a1b2c3`, 22 tabelle, indice GIN `ix_segnalazioni_testo_tsv` con 26 hit su `?q=graffio`, partizionamento mensile `access_log`, ruolo `buby_admin_ro`, concorrenza `SELECT ... FOR UPDATE` `[201, 409]`, `proroga`, `annulla` e GDPR `DELETE /auth/me` con audit `utente_id=NULL`), foto locali in `buby-rent/uploads/` condivise con `worker` (`/code/uploads`), e consegna reale di 3 email `worker` → Mailpit (`:8025`);
   - suite API `pytest` (**94 test verdi**, incluse 18 migrazioni Alembic `0001`→`d8e9f0a1b2c3`, cancellazione GDPR sotto FK attive, proroga noleggio, dashboard segnalazioni + validazione ML, upload/retention foto locali, MFA, lockout, audit, export pseudonimizzato);
   - suite frontend Bun: **28 test Vitest verdi** (7 file), `tsc --noEmit` (0 errori), ESLint senza Prettier (0 errori);
   - validazione statica Compose (`docker compose ... config --quiet` senza warning) e `bash -n buby-rent/carica_dati_dai.sh`;
   - controllo sintattico/critico Ruff (`E9,F63,F7,F82`) e riallineamento della pipeline CI `.github/workflows/ci-cd.yml`.

## Matrice dei requisiti (confronto 23/11 → 17/12/2026)

| # | Requisito della traccia | Esito 23/11 | Esito 17/12 | Evidenza attuale |
| --- | --- | --- | --- | --- |
| R1 | Dati strutturati e non strutturati puliti, documentati, nel formato concordato (schema, formato API, esempi di risposta) | Parziale | **Soddisfatto** | Pipeline `01`–`07` eseguita; `dai/DIZIONARIO_DATI.md` (24 dataset); `docs/CONTRATTO-DATI.md` (contratto bidirezionale unificato, 71 operazioni, 12 esempi JSON verificati); 5 sedi allineate; import idempotente con **0 scarti** (150 veicoli, 38 tariffe, 11.306 prenotazioni, 1.864 manutenzioni, 3.439 segnalazioni classificate + 3.439 classificazioni ML, 65 KPI, 60 previsioni domanda, 60 previsioni prezzo); export inverso pseudonimizzato `app/export_dai.py`. |
| R2 | Almeno una componente di analisi (KPI richiesti dal caso) | Mancante | **Soddisfatto** | Tutti gli 8 KPI calcolati in `07_kpi_flotta.ipynb`, esportati in `dai/kpi/`, documentati in `dai/REPORT_RISULTATI.md` e visualizzati in `/dashboard` (inclusi **Utilizzo flotta %**, ricavi, giorni di fermo, noleggi, valutazione media) insieme al grafico previsione domanda `ridge_v1` (`06_previsione_domanda.ipynb`, WAPE sede 12,5%) e al pricing dinamico `ridge_pricing_v1`. |
| R3 | Almeno una componente di elaborazione testi/email (classificazione, estrazione, sintesi) | Mancante | **Soddisfatto** *(revisione umana Felipe in corso)* | Notebook `05_classificatore_comunicazioni.ipynb`: scrubber PII a 0 residui, sintesi estrattiva PII-free, estrazione targa (1.129 targhe, 99,38% match flotta), confronto offline Baseline TF-IDF+LogReg (99,4% acc. 16 cat., 0,9991 macro-F1 3 cat. app) vs RAG k-NN `char_wb` (Recall@5 99,5%, urgenza 87,0% / 91,6% clienti), cella RAG+LLM pronta su `LLM_API_KEY`; 3.439 segnalazioni importate e validabili da UI. Campione cieco `dai/modelli/campione_verifica_umana.csv` (50 casi) pronto per la firma di Felipe. |
| R4 | Applicazione web funzionante con database, API, interfaccia (dashboard, ricerca, visualizzazioni) che usa i dati reali DAI | Parziale | **Soddisfatto** | 71 operazioni API, 22 tabelle, 18 migrazioni Alembic, RBAC completo (`cliente`, `operatore` per sede, `ceo` sola lettura, `admin`), disponibilità con manutenzioni/trasferimenti pianificati, area cliente completa (5 rotte con tariffe DAI + override ML, **proroga** e annullamento, wizard segnalazioni con foto locali) e dashboard staff completa (flotta, check-in/out con foto, fermi, manutenzioni, trasferimenti, segnalazioni `?q=` + validazione ML, comunicazioni interne cifrate, KPI utilizzo/ricavi/fermi, previsioni domanda, gestione utenti, MFA). Verificata live su stack Podman + PostgreSQL 16 + Mailpit. |
| R5 | Documentazione tecnica (architettura, API) | Parziale | **Soddisfatto** | `DOCUMENTAZIONE.md`, `docs/CONTRATTO-DATI.md`, `buby-rent/README.md`, `buby-rent/INTEGRAZIONE-FRONTEND-BACKEND.md`, `buby-rent/DEMO.md`, `FEATURES_TODO.md`, `dai/DIZIONARIO_DATI.md`, `dai/REPORT_RISULTATI.md` e `dai/README.md` riallineati ai numeri e alle scelte attuali. |
| R6 | Repository del codice e istruzioni di installazione | Parziale | **Soddisfatto** | Docker/Podman Compose modulare (locale containerizzato + foto in `./uploads` montate su `api` e `worker`), `./carica_dati_dai.sh --analytics`, `.env.example` pulito, CI `.github/workflows/ci-cd.yml` corretta (percorsi `./buby-rent/*`, Bun, Ruff critici, PostgreSQL 16, Playwright `@demo`, build Docker multi-stage). *Nota sicurezza:* rimuovere `.env` dal tracking git prima della consegna finale. |
| R7 | Demo finale davanti all'azienda | Da fare | **Da fare (22/01/2027)** | Guida operativa pronta in `buby-rent/DEMO.md`; restano prove pre-demo su stack containerizzato locale, rotazione credenziali in `.env`, firma verifica umana di Felipe e slide/prova generale. |
| R8 | GDPR, anonimizzazione, NDA e uso responsabile dell'AI | Parziale | **Soddisfatto (tecnico)** | Cifratura Fernet + blind index + rotazione chiavi, diritti artt. 15–17/20, audit nominativo `AccessLog` partizionato per mese senza PII nei log, retention automatica nel worker (`./uploads` condiviso) + CLI, verifica email, MFA TOTP, lockout 423, pseudonimizzazione `export_dai.py`, scrubber PII a 0 residui, testo libero trattato come input non fidato. Restano organizzativi con il cliente (fuori codice): informativa definitiva, registro trattamenti, NDA. |
| R9 | Rispetto delle scadenze | Rispettato | **In linea per il 22/01/2027** | Estensioni post-SAL 1 additive e documentate in `docs/CONTRATTO-DATI.md` e migrazioni Alembic; demo finale fissata al 22/01/2027. |
| R10 | WSA: architettura, backend con auth, frontend, integrazione, test e rilascio | Parziale | **Soddisfatto** *(deploy confermato locale containerizzato)* | Architettura modulare `services/` + `routers/`, JWT+Redis (Supabase rimosso), frontend completo, import DAI integrato, 94 test API + 28 Vitest + Playwright `@demo`, deploy locale containerizzato su Podman e storage foto su filesystem locale verificati dal vivo. |
| R11 | Criteri comuni: collaborazione, chiarezza documentazione, efficacia demo | Parziale | **Pronto pre-demo** | Contratto unico WSA↔DAI, documentazione coerente, report DAI completo; mancano la firma di Felipe sul campione e le prove finali dal vivo. |

## Chiusura dei P0 individuati il 23/11

Tutti i 6 bloccanti P0 della verifica iniziale sono stati risolti:
1. KPI reali e previsioni `ridge_v1` in dashboard (nessun grafico mock nella vista reale).
2. Classificatore NLP completo (`05_classificatore_comunicazioni.ipynb`) + 3.439 segnalazioni classificate e validabili in UI.
3. 5 sedi DAI unificate tra CSV, seed, test, frontend e `./carica_dati_dai.sh --analytics`.
4. Sedi lette da `/dashboard/sedi`.
5. Area cliente (5 rotte, inclusa proroga) e operatività staff (check-in/out con foto, segnalazioni `?q=` + ML, comunicazioni cifrate) completate; CEO strettamente in sola lettura anche in UI.
6. Pipeline CI `.github/workflows/ci-cd.yml` e documenti riallineati.

## Attività residue prima del 22 gennaio 2027

1. **Rotazione credenziali e igiene `.env`**: sostituire le password di default (`ADMIN_PASSWORD`, `OPERATORE_PASSWORD`, `CEO_PASSWORD`, `PGADMIN_*`) in `.env`, ricreare il DB con `./carica_dati_dai.sh --analytics`, rimuovere `.env` dal tracking git (`git rm --cached .env`) e decommentare `.env` in `.gitignore`.
2. **Playwright E2E (`@demo` + `@stack`)**: eseguire `bun run test:e2e` contro `http://localhost:3000` e `http://localhost:8000`.
3. **Verifica umana a campione (DAI)**: compilazione di `esito_*` e `note_revisore` da parte di Felipe su `dai/modelli/campione_verifica_umana.csv` e completamento della tabella di firma in `dai/REPORT_RISULTATI.md`.
4. **Presentazione**: slide finali e prova generale di 15–20 minuti.

## Cosa non è stato ancora verificato (al 17/12/2026)

- Esecuzione Playwright browser (`@demo` e `@stack`) in locale (coperta in CI da `e2e-demo`).
- Revisione umana manuale di Felipe su `dai/modelli/campione_verifica_umana.csv`.
- Eventuale esecuzione online della cella RAG + LLM in `05_classificatore_comunicazioni.ipynb` (subordinata ad approvazione cliente / fornitura `LLM_API_KEY`).
- Deploy cloud HTTPS, storage S3/Cloudflare R2 e monitoraggio Prometheus/Grafana (esplicitamente posticipati rispetto alla demo locale containerizzata).
