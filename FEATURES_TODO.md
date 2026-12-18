# Feature backlog – Buby Rent

## Panoramica

Stato aggiornato delle funzionalità di **Buby Rent** (allineato a `AGENTS.md`, `DOCUMENTAZIONE.md` e `docs/CONTRATTO-DATI.md`) in vista della **demo finale del 22 gennaio 2027**.

**Decisioni architetturali confermate per la demo finale:**
- **Deploy:** modalità **locale containerizzata** (Docker/Podman Compose con `docker-compose.yml` + `docker-compose.dev.yml`, PostgreSQL 16, Redis 7, Mailpit, pgAdmin read-only).
- **Storage foto:** **filesystem locale** (`UPLOAD_DIR=/code/uploads` montato su `./uploads` sia in `api` sia in `worker`, lasciando `S3_ENDPOINT=` vuoto). Il backend S3-compatible (`services/storage.py`) rimane pronto per un'eventuale evoluzione futura verso Cloudflare R2 o S3 self-hosted.

---

| # | Feature | Stato attuale | Note / evoluzioni future |
|---|---------|---------------|--------------------------|
| **1** | **Gestione utenti da parte dell'admin** | ✅ **Completata** – Endpoint `GET/POST/PUT/DELETE /admin/utenti` (password opzionale in PUT) + UI in `/dashboard` (creazione operatori, cambio ruolo/sede, eliminazione). | — |
| **2** | **Manutenzioni e trasferimenti pianificati nella disponibilità** | ✅ **Completata** – `availability.ha_impegni_pianificati` integrata in `GET /veicoli/disponibili`, `POST /prenotazioni` e `POST /prenotazioni/{id}/proroga` + UI dashboard + test di conflitto (`test_disponibilita_impegni.py`). | — |
| **3** | **Upload e conservazione sicura delle foto** | ✅ **Completata** – `POST/GET/DELETE /foto` (MIME validato, 5 MB, nome UUID, protezione path traversal, RBAC sede/proprietà, audit) + integrazione React nel wizard segnalazioni e nel check-in/check-out ispezioni + `./uploads:/code/uploads` condiviso con `worker`. | Storage confermato per la demo: **filesystem locale**. S3/R2 resta opzionale in futuro. |
| **4** | **Dati reali DAI, contratto dati, KPI, previsioni e NLP** | ✅ **Completata** – Dizionario dati (`dai/DIZIONARIO_DATI.md`), contratto unificato (`docs/CONTRATTO-DATI.md`), report risultati (`dai/REPORT_RISULTATI.md`), import idempotente con 0 scarti (`./carica_dati_dai.sh --analytics`: 150 veicoli, 38 tariffe, 11.306 prenotazioni, 1.864 manutenzioni, 3.439 segnalazioni classificate + classificazioni ML, 65 KPI mensili, 60 previsioni domanda, 60 previsioni prezzo), export inverso pseudonimizzato (`app.export_dai`), UI dashboard KPI (con Utilizzo flotta %), previsioni domanda e validazione ML segnalazioni. | Compilazione finale della verifica umana a campione su `dai/modelli/campione_verifica_umana.csv` (Felipe); eventuale run RAG + LLM solo previa approvazione cliente / `LLM_API_KEY`. |
| **5** | **Migrazioni Alembic** | ✅ **Completata** – 18 revisioni (`0001` → `d8e9f0a1b2c3`, 22 tabelle, inclusa `ON DELETE SET NULL` su FK utenti per `DELETE /auth/me` GDPR), applicate e verificate su PostgreSQL 16 reale. | — |
| **6** | **Copertura test, verifiche live e CI/CD** | ✅ **Completata** – **94 test API pytest**, **28 test Vitest**, `tsc --noEmit`, ESLint, CI `.github/workflows/ci-cd.yml` corretta + **verifiche live completate su stack Podman** (PG16 concorrenza `FOR UPDATE`, GIN FTS, partizioni, GDPR delete, foto locali condivise con `worker`, consegna email `worker` → Mailpit). | Prima della demo: esecuzione Playwright `@demo`/`@stack` su stack attivo. |
| **7** | **Area cliente e flussi operatore/CEO nel frontend** | ✅ **Completata** – Area cliente (5 rotte: login/registrazione GDPR, ricerca con tariffe DAI + override dinamico `previsioni_prezzo`, prenotazione con extra, storico con annullamento e **proroga noleggio**, wizard segnalazioni con foto) + dashboard staff (flotta, check-in/check-out con foto, fermi, manutenzioni, trasferimenti, segnalazioni `?q=` + validazione ML, comunicazioni interne cifrate, KPI utilizzo/ricavi/fermi, previsioni domanda, utenti admin, MFA; CEO in sola lettura). | — |
| **8** | **Retention GDPR, audit accessi, verifica email, MFA e lockout** | ✅ **Completata** – `AccessLog` partizionato per mese su PG + `GET /admin/audit`, job giornaliero di retention nel worker + CLI `python -m app.retention`, verifica email con token Redis 24h, MFA TOTP + recovery code, refresh token Redis + logout blacklist, lockout 5 tentativi → HTTP 423 (15 min). | Provider SMTP esterno con DPA = sola configurazione `SMTP_*` in produzione (demo resta su Mailpit `:8025`). |
| **9** | **Rimozione Supabase Auth** | ✅ **Completata** – Migrazione `0002`, rimozione completa di `supabase_auth.py` e `identita_supabase`; solo JWT proprietario HS256 + Redis. | — |
| **10** | **Deploy cloud HTTPS e monitoraggio** | ⏸️ **Fuori scope demo (evoluzione futura)** – Per la demo del 22/01/2027 è confermato il **deploy locale containerizzato**. | Reverse proxy HTTPS, monitoraggio Prometheus/Grafana e segreti gestiti in cloud per un eventuale rilascio in produzione. |

---

## Checklist residua pre-demo (22 gennaio 2027)

1. **Rotazione credenziali in `.env`**: sostituire le password di default (`ADMIN_PASSWORD`, `OPERATORE_PASSWORD`, `CEO_PASSWORD`, `PGADMIN_*`), ricreare il DB con `down -v` (poi `./carica_dati_dai.sh --analytics`) e rimuovere `.env` dal tracking git (decommentando `.env` in `.gitignore`).
2. **Playwright E2E (`@demo` + `@stack`)**: eseguire `bun run test:e2e` contro lo stack attivo su `:3000`/`:8000` dopo la rotazione delle credenziali.
3. **Verifica umana DAI**: completare le colonne `esito_*` e `note_revisore` in `dai/modelli/campione_verifica_umana.csv` (Felipe) e aggiornare la tabella di firma in `dai/REPORT_RISULTATI.md`.
4. **Presentazione**: slide finali e prova generale seguendo `buby-rent/DEMO.md`.

---

*File aggiornato il 2026-12-17 — Allineato allo stato finale pre-demo (deploy locale containerizzato e storage foto locale confermati).*
