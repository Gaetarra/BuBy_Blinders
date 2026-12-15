# Demo finale · Buby Rent

Guida alla presentazione finale del Project Work (ITS Academy ICT Piemonte · **22 gennaio 2027**).
Durata suggerita: **15–20 minuti** + Q&A. Il backend deve essere avviato e popolato con i dati DAI.

---

## 1. Preparazione (il giorno prima o la mattina stessa)

```bash
cd buby-rent

# 1. Verifica variabili d'ambiente (password non di default, chiavi vere)
cat ../.env   # SECRET_KEY, ENCRYPTION_KEYS, BLIND_INDEX_KEY, ADMIN_PASSWORD, CEO_PASSWORD...

# 2. Ricostruisci e parti da un database pulito con i dati reali DAI
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env down -v
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file ../.env up -d --build
#    → alembic upgrade head esegue le migrazioni 0001–0005 automaticamente

# 3. Carica i dati reali del team DAI (5 sedi, 64 veicoli, 4.905 prenotazioni,
#    KPI mensili, previsioni domanda)
./carica_dati_dai.sh --analytics

# 4. Verifiche pre-demo
curl -s http://localhost:8000/health                      # {"status":"ok"}
docker compose exec api alembic current                   # 0005 (head)
docker compose exec api python -m pytest -q               # 33 test API
```

**Checklist proiettore:** http://localhost:3000 (frontend) e http://localhost:8000/docs (OpenAPI) aperti in due tab.

---

## 2. Racconto (slide 1–3) · ~3 min

1. **Il problema**: flotta dispersa su 5 sedi, prenotazioni su carta/CSV, segnalazioni libere in email e WhatsApp, prezzi statici.
2. **La soluzione**: un'unica piattaforma — cliente prenota con **prezzi calcolati dai modelli predittivi DAI**, operatore gestisce flotta/manutenzioni/trasferimenti, CEO monitora i **KPI economici**.
3. **L'architettura**: FastAPI + PostgreSQL (schema versionato con Alembic, 21 tabelle), React/TanStack, Docker Compose con profili dev/prod, pipeline CI/CD su GitHub Actions. **Privacy by design**: cifratura applicativa Fernet + blind index, minimizzazione, audit, retention.

---

## 3. Demo · ~12 min

### 3.1 Area clienti — ricerca e prenotazione con prezzi ML (5 min)

Accedi come cliente di demo: crea un account nuovo o usa uno registrato.

| Passo | Cosa mostrare | Cosa sottolineare |
|---|---|---|
| `/clienti/login` | Registrazione nuovo cliente (nome, tipo, consenso privacy) | **GDPR**: consenso esplicito salvato con versione informativa |
| `/clienti/veicoli` | Scegli sede (Torino Lingotto), date, filtro categoria "auto" | Solo mezzi **realmente disponibili** nel periodo (no sovrapposizioni) |
| card risultati | Prezzo giornaliero e settimanale con **confidence score** | I prezzi arrivano dal **modello predittivo del team DAI**, non da una tariffa fissa |
| `/clienti/prenotazione` | Riepilogo con badge *"prezzo da modello predittivo"*, assicurazione extra, conferma | Trasparenza del prezzo + cauzione |
| `/clienti/prenotazioni` | La prenotazione appena creata nella sezione attive | Storico separato |
| `/clienti/segnalazioni` | Wizard: veicolo → categoria/urgenza → descrizione + foto | **Upload sicuro**: MIME validato, 5 MB, accesso solo autorizzato |

### 3.2 Area operatore — gestione flotta (4 min)

Esci, accedi come **operatore di Torino Lingotto**: `operatore.lingotto@buby.it` / `operatore12345`.

| Passo | Cosa mostrare | Cosa sottolineare |
|---|---|---|
| Dashboard | KPI flotta **confinati alla propria sede** (lato server) | RBAC: il DB conferma il ruolo a ogni richiesta |
| Tabella flotta | Cambio stato veicolo (es. → manutenzione) | Riflesso immediato nella disponibilità |
| Fermi prioritari | Veicoli danneggiati/in manutenzione ordinati per priorità | Riduzione tempi di fermo (obiettivo del caso) |

### 3.3 Vista CEO — KPI economici e previsioni (3 min)

Esci, accedi come CEO: `buby@buby.it` / `buby12345`.

| Passo | Cosa mostrare | Cosa sottolineare |
|---|---|---|
| Card KPI DAI | **Ricavi, tasso utilizzo, giorni fermo, valutazione media** per le 5 sedi (mese corrente) | Dati **reali** del team DAI (kpi_sede_mese.csv), contratto congelato al SAL |
| Grafico "Domanda prevista" | Serie settimanali per sede dal modello `ridge_v1` | Previsioni usate anche per il pricing visto dal cliente |
| Selettore sedi | Passa da una sede a "Tutte le sedi" | CEO in **sola lettura**, admin può selezionare |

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

- **Numeri**: 46 endpoint, 21 tabelle, 13 migrazioni Alembic, test automatici completi, 12 servizi Compose (con Redis e MinIO opzionale), CI/CD completa.
- **Metodo**: branch per fase (0→7), tag `pre-rewrite` come rete di sicurezza, sempre un ramo funzionante, contratto dati congelato al SAL rispettato.
- **Sviluppi futuri**: notifiche email reali (provider SMTP), verifica email al registro, MFA per gli operatori, deploy su cloud con reverse proxy HTTPS, integrazione diretta modello DAI in-process.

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
