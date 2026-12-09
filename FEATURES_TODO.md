# Feature backlog – Buby Rent

## Panoramica
Di seguito sono elencate le funzionalità ancora da implementare nel progetto **Buby Rent** (secondo il backlog definito in `AGENTS.md`).  Per ciascuna feature è indicato lo **stato attuale**, le **mancanze** e i **passi consigliati** per completarla.

---

| # | Feature | Stato attuale | Cosa manca |
|---|---------|---------------|------------|
| **1** | **Gestione utenti da parte dell'admin** (creare operatori, cambiare ruoli) | ✅ **Completata** – Endpoint `POST/PUT/DELETE /admin/utenti` con controlli di ruolo, service `admin.py`, router `admin.py`. | • UI admin per inserimento/modifica operatori. |
| **2** | **Includere manutenzioni e trasferimenti pianificati nel calcolo della disponibilità** | Disponibilità attuale gestita solo in `availability.py` sulle prenotazioni. | • Estendere la logica di disponibilità per considerare gli stati **`Manutenzione`** e **`Trasferimento`**.<br>• Aggiornare le query DB in `availability.py`.<br>• UI per visualizzare e inserire manutenzioni/trasferimenti.<br>• Test di conflitto (prenotazione vs manutenzione). |
| **3** | **Upload e conservazione sicura delle foto** (segnalazioni, ispezioni, manutenzioni) | ✅ **Backend completato** – `POST/GET/DELETE /foto` con validazione MIME (JPG/PNG/WebP), limite 5 MB, nome random su disco, path-traversal protetto, autorizzazione per sede/proprietà, audit. | • Aggiornare componenti React per preview/upload. |
| **4** | **Import di previsioni/KPI del team DAI** (pseudonimizzazione) | ✅ **Completata** – Modulo `analytics/` con tabelle `kpi`, `previsioni_prezzo`, `classificazioni_segnalazione`; service `analytics.py`, router `analytics.py` (11 endpoint); import DAI con `--analytics`. | • UI per visualizzare i KPI per sede nel frontend. |
| **5** | **Migrazioni Alembic** (sostituire `Base.metadata.create_all()`) | ✅ **Completata** – Baseline `0001` + `0002` (rimuove `identita_supabase`) + `0003` (analytics), applicate all'avvio da `docker compose up`. | |
| **6** | **Ampliare la copertura test** (unit e integrazione) | ✅ **Base completata** – 22 test API + 4 migrazioni + 5 import DAI = **31 test**. | • Scrivere test per le feature 2‑3 sopra.<br>• Aggiungere test di performance/concorrenza per `SELECT … FOR UPDATE`. |
| **7** | **Completare area cliente e flussi operatore nel frontend** | ✅ **Completata** – Area cliente (5 rotte con ricerca, prezzi ML, wizard segnalazioni) + dashboard operatore/CEO con KPI economici DAI e grafico previsioni domanda reali. | • Test end-to-end (Playwright). |
| **8** | **Retention, audit nominativo degli accessi, verifica email, lettore IMAP/provider** | ✅ **Audit e retention completati** – `AccessLog` (lettura dati personali, export/rettifica/cancellazione GDPR, foto) consultabile da admin; retention giornaliera nel worker (email 90gg, clienti inattivi 2 anni, foto 3 anni, audit 5 anni) + CLI `python -m app.retention`. | • Servizio email reale in produzione (Mailgun/Gmail) al posto di Mailpit. |
| **9** | **Rimozione Supabase Auth** | ✅ **Completata** – Rimosso `supabase_auth.py`, `identita_supabase` table, dipendenze da config/deps/auth/schemas. Solo JWT proprietario. | |

---

## Priorità consigliata (in ordine di implementazione)
1. **Disponibilità con manutenzioni/trasferimenti** – evita prenotazioni su veicoli non disponibili.
2. **Upload foto sicuro** – richiesto per le segnalazioni e le ispezioni.
3. **Ampliare copertura test** – garantisce stabilità delle nuove feature.
4. **Completare UI cliente** – migliora l'esperienza utente finale.
5. **Retention & audit** – requisiti di sicurezza e conformità a lungo termine.

---

## Come procedere
- **Apri una issue** per ciascuna voce (es. `feature/availability-maintenance-transfer`).
- **Stabilisci uno sprint** di 2‑3 settimane per completare le prime tre priorità.
- **Aggiorna la documentazione** (`README.md`, `DOCUMENTAZIONE.md`) al termine di ogni feature.
- **Esegui la CI** (`docker compose exec api pytest`) per verificare che tutti i test passino.

---

*File aggiornato il 2026‑12‑03 – Phase 7 completata (Upload foto, audit accessi, retention GDPR).*