# Contratto dati unificato WSA ↔ DAI – Buby Rent (Caso 3)

Fonte di verità unica per lo scambio dati tra il team **DAI** (`dai/`) e il team **WSA** (`buby-rent/`): definisce formati CSV, ordine di importazione, chiavi di idempotenza, regole di pseudonimizzazione, schema delle API REST ed esempi reali di richiesta e risposta JSON.

Per il dettaglio colonna per colonna di tutti i file (anagrafiche, dati puliti, export, KPI e modelli) vedi [dai/DIZIONARIO_DATI.md](../dai/DIZIONARIO_DATI.md); per l'analisi dei KPI, dei modelli predittivi/NLP e dell'audit a campione vedi [dai/REPORT_RISULTATI.md](../dai/REPORT_RISULTATI.md). La specifica OpenAPI 3.1 interattiva è servita live dall'API su `/docs`.

---

## 1. Architettura dello scambio dati

```mermaid
flowchart LR
    subgraph DAI["Team DAI (dai/)"]
        NB1["Notebook 01–03<br/>Pulizia dati"] --> NB4["Notebook 04<br/>veicoli, prenotazioni,<br/>manutenzioni, segnalazioni"]
        NB1 --> NB5["Notebook 05<br/>Classificatore NLP<br/>(tfidf_logreg_v1 + RAG k-NN)"]
        NB1 --> NB6["Notebook 06<br/>Previsione domanda & pricing<br/>(ridge_v1 / ridge_pricing_v1)"]
        NB1 --> NB7["Notebook 07<br/>KPI flotta"]
        NB4 --> EXP["dai/export_app/*.csv"]
        NB5 --> EXP
        NB5 --> CLF["dai/modelli/classificatore_v1.json.gz"]
        NB6 --> EXP
        NB6 --> MOD["dai/modelli/previsioni.csv"]
        NB7 --> KPI["dai/kpi/kpi_sede_mese.csv"]
    end

    subgraph WSA["Applicazione WSA (buby-rent/)"]
        IMP["app.import_dai /dai --analytics"] --> DB[("PostgreSQL 16<br/>22 tabelle · Fernet + blind index")]
        DB --> API["FastAPI REST<br/>71 operazioni · /docs"]
        API --> FE["Frontend React/TanStack<br/>/clienti/* · /dashboard"]
        DB --> EOUT["app.export_dai<br/>(pseudonimizzato, senza PII)"]
    end

    EXP --> IMP
    MOD --> IMP
    KPI --> IMP
    CLF -->|"inferenza live ~25 ms (zero pickle/PII)"| API
    EOUT -->|"CSV senza nomi/email/telefoni/CF/IBAN"| DAI
```

### Regole di governance e compatibilità
1. **Compatibilità retroattiva:** lo schema concordato al SAL 1 viene esteso solo in modo additivo (nuove colonne/campi opzionali); gli importatori leggono i CSV per intestazione (`csv.DictReader`).
2. **Idempotenza:** ogni file di scambio possiede una chiave univoca naturale (`targa`, `codice_esterno`, `(sede, mese)`, ecc.) che consente di rilanciare l'import senza creare duplicati.
3. **Sedi allineate (5):** `Torino Lingotto` (`TOR`), `Alba` (`ALB`), `Bardonecchia` (`BAR`), `Stresa` (`STR`), `Casale Monferrato` (`CAS`).
4. **Identificativo veicolo:** `targa` per auto/furgoni (`GL305PT`); `codice_asset` per le e-bike (`EB-TOR-001`). Tipo veicolo normalizzato in `auto | furgone | ebike`.
5. **Date e valute:** ISO 8601 senza fuso orario in UTC (`YYYY-MM-DD`, `YYYY-MM-DD HH:MM`, `YYYY-MM-DDTHH:MM:SS`); importi in EUR con separatore decimale `.`.
6. **Sicurezza e uso responsabile dell'AI:**
   - i dati personali in ingresso (`nome_cliente`, `email_cliente`, ecc.) sono cifrati da SQLAlchemy (`StringaCifrata`, Fernet) con `email_idx` HMAC;
   - i testi liberi sono considerati **input non fidato** e non innescano mai azioni automatiche (annullamenti, rimborsi, cambi stato);
   - in uscita verso DAI (`app.export_dai`) nomi ed email sono sostituiti da `cliente_id` numerico e i testi sono depurati da email, telefoni, CF e IBAN;
   - `_ground_truth` non è mai usato come feature o in fase di pulizia.

---

## 2. Contratto file CSV: DAI → WSA (`app.import_dai`)

Comando unico consigliato (da `buby-rent/`):

```bash
./carica_dati_dai.sh --analytics
# oppure, su stack già avviato:
docker compose --env-file ../.env exec api python -m app.import_dai /dai --analytics
```

### Ordine di importazione, schema e chiavi di idempotenza

| # | File | Flag | Righe attese | Colonne obbligatorie (e principali opzionali) | Chiave idempotenza | Tabella DB |
| --- | --- | --- | ---: | --- | --- | --- |
| 1 | `dai/export_app/tariffe.csv` | default | 38 | `codice_tariffa`, `tipo_veicolo`, `categoria_tariffaria`, `tariffa_giorno_eur`, `valido_dal`, `valido_al`, `attiva` (+ 23 opzionali; `sede` vuoto = globale) | `(codice_tariffa, tipo_veicolo, categoria_tariffaria, sede, valido_dal, valido_al)` | `tariffe` |
| 2 | `dai/export_app/veicoli.csv` (+ `files/flotta_con_tariffe.csv`) | default | 150 | `sede`, `citta`, `tipo`, `targa`, `stato`, `km` (arricchiti da `flotta_con_tariffe.csv` su `targa`/`codice_asset`) | `targa` | `veicoli`, `sedi` |
| 3 | `dai/export_app/prenotazioni.csv` | default | 11.306 | `codice_esterno`, `email_cliente`, `nome_cliente`, `targa`, `inizio`, `fine`, `stato` | `codice_esterno` (fallback: `veicolo_id, cliente_id, inizio, fine`) | `prenotazioni`, `clienti` |
| 4 | `dai/export_app/manutenzioni.csv` | default (se presente) | 1.864 | `codice_esterno`, `targa`, `descrizione`, `stato`, `inizio` (+ `codice_veicolo`, `codice_prenotazione_origine`, `tipo_intervento`, `officina`, `fine`, `km_veicolo`, `costo_eur`, `addebitato_cliente`) | `codice_esterno` | `manutenzioni` |
| 5 | `dai/export_app/segnalazioni.csv` | automatico se classificato (altrimenti `--segnalazioni`) | 3.439 | `codice_esterno`, `email_mittente`, `testo`, `ricevuta_il`, `targa`, `categoria`, `urgenza`, `sintesi` (+ `codice_prenotazione`, `canale`, `oggetto`, `targa_estratta`) | `codice_esterno` | `segnalazioni` |
| 6 | `dai/export_app/previsioni_prezzo.csv` | `--analytics` | 60 | `sede` (o `id_sede`/`sede_id`), `veicolo_tipo`, `data_inizio`, `data_fine`, `prezzo_giornaliero`, `prezzo_settimanale`, `confidence`, `modello` (+ feature di spiegazione in JSON) | `(sede_id, veicolo_tipo, data_inizio, data_fine, modello_utilizzato)` | `previsioni_prezzo` |
| 7 | `dai/export_app/classificazioni_segnalazioni.csv` | `--analytics` | 3.439 | `codice_esterno` (o `segnalazione_id`), `categoria`, `urgenza`, `confidence`, `modello` (+ `categoria_dettagliata`, `sintesi`, `targa_estratta` in JSON) | `segnalazione_id` (risolto via `codice_esterno`) | `classificazioni_segnalazione` |
| 8 | `dai/kpi/kpi_sede_mese.csv` | `--analytics` | 65 | `id_sede`, `sede`, `mese`, `n_veicoli`, `noleggi_totali`, `noleggi_effettivi`, `ricavi_eur`, `ricavo_medio_eur`, `giorni_noleggiati`, `giorni_flotta`, `giorni_fermo`, `tasso_utilizzo_%`, `tasso_utilizzo_netto_%`, `tasso_annullamento_%`, `tasso_no_show_%`, `interventi_manut`, `costo_manut_eur`, `valutazione_media` | `(sede_id, mese)` | `kpi_sede_mese` |
| 9 | `dai/modelli/previsioni.csv` | `--analytics` | 60 | `sede`, `tipo_veicolo`, `settimana_inizio`, `noleggi_previsti`, `modello_versione` | `(sede_id, tipo_veicolo, settimana_inizio)` | `previsioni_domanda` |

### Effetti di stato coerenti in importazione
- Una prenotazione `in_corso` porta il veicolo da `disponibile` a `noleggiato`.
- Una manutenzione `in_corso` porta il veicolo da `disponibile` a `in_manutenzione` (senza sovrascrivere un veicolo già `noleggiato`); su dataset reale risultano 109 `disponibile`, 30 `noleggiato`, 11 `in_manutenzione`.
- `segnalazioni.csv` viene importato automaticamente se almeno una riga ha uno tra `categoria`, `urgenza`, `sintesi`, `targa_estratta` valorizzato; con i file generati dal notebook `05`, tutte le **3.439** righe hanno `categoria`, `urgenza` e `sintesi` compilati (`targa_estratta` su 1.129 righe).
- **Inferenza live (`dai/modelli/classificatore_v1.json.gz`):** oltre all'import batch dei CSV, il notebook `05` esporta i soli pesi numerici del modello (`TF-IDF+LogReg` per categoria + indice CSC `RAG k-NN char_wb` per urgenza, zero pickle e zero testi/PII). L'API carica l'artefatto da `CLASSIFICATORE_MODEL_PATH` (default `/dai/modelli/classificatore_v1.json.gz`) e classifica automaticamente le nuove segnalazioni create via `POST /veicoli/{id}/segnalazioni` e i danni rilevati al check-out (`modello_utilizzato = "tfidf_logreg_rag_knn_v1"`), inserendole in coda pending (`validato_da = NULL`) senza mai modificare autonomamente la categoria scelta dall'utente.

---

## 3. Contratto file CSV: WSA → DAI (`app.export_dai`, pseudonimizzato)

```bash
docker compose --env-file ../.env exec api python -m app.export_dai --out-dir /tmp/dai_export
```

| File | Colonne | Regole privacy |
| --- | --- | --- |
| `prenotazioni_pseudonimizzate.csv` | `prenotazione_id, cliente_id, targa, sede_ritiro, sede_riconsegna, inizio, fine, stato, canale, formula_tariffa` | Nessun nome, email, telefono o P.IVA; solo `cliente_id` numerico opaco |
| `segnalazioni_pseudonimizzate.csv` | `segnalazione_id, cliente_id, targa, categoria, testo_pseudonimizzato, creato_il` | Email, telefoni IT, codici fiscali e IBAN nel testo sostituiti da `[rimosso]` |

---

## 4. Contratto API REST (71 operazioni OpenAPI 3.1)

- **Base URL dev/demo:** `http://localhost:8000` (OpenAPI live: `http://localhost:8000/docs`)
- **Autenticazione:** `Authorization: Bearer <access_token>` (JWT HS256 con claim `jti` verificato in blacklist Redis; refresh token opaco 30 gg su Redis; ruolo e sede letti dal DB a ogni richiesta).
- **Codici HTTP standard:**
  - `200 OK` / `201 Created` / `204 No Content`: operazione riuscita
  - `401 Unauthorized`: token assente, scaduto, malformato o revocato in blacklist
  - `403 Forbidden`: ruolo insufficiente o tentativo di operare fuori dalla propria sede (operatore)
  - `404 Not Found`: risorsa inesistente o non visibile al chiamante
  - `409 Conflict`: conflitto di dominio (doppia prenotazione, overlap con manutenzione/trasferimento, email duplicata, cancellazione account con noleggi attivi)
  - `422 Unprocessable Entity`: validazione payload/parametri fallita (es. `fine <= inizio`, stato non valido)
  - `423 Locked`: account bloccato per 15 min dopo 5 login errati consecutivi

### Mappa completa degli endpoint per area

| Area | Endpoint | Ruoli ammessi |
| --- | --- | --- |
| **Sistema** (1) | `GET /health` | Pubblico |
| **Auth, MFA & GDPR** (15) | `POST /auth/register`, `POST /auth/login`, `POST /auth/login/mfa`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `PATCH /auth/me`, `GET /auth/me/dati`, `DELETE /auth/me`, `POST /auth/verifica-email`, `GET /auth/verifica-email/{token}`, `POST /auth/resend-verification`, `POST /auth/mfa/setup`, `POST /auth/mfa/enable`, `POST /auth/mfa/disable` | Pubblico (login/register/verifica) · Autenticato · Staff (MFA) |
| **Veicoli & Prenotazioni** (10) | `GET /veicoli/disponibili`, `PATCH /veicoli/{id}/stato`, `POST /veicoli/{id}/rientro-servizio`, `GET/POST /prenotazioni`, `POST /prenotazioni/{id}/annulla`, `POST /prenotazioni/{id}/proroga`, `POST /prenotazioni/{id}/checkin`, `POST /prenotazioni/{id}/checkout`, `GET /prenotazioni/{id}/ispezioni` | Pubblico (`disponibili`) · Cliente (proprie) · Operatore (sua sede) · Admin |
| **Segnalazioni, Manutenzioni, Trasferimenti** (8) | `GET/POST /veicoli/{id}/segnalazioni` (`?q=` FTS), `GET /clienti/segnalazioni`, `GET/POST /veicoli/{id}/manutenzioni`, `GET/POST /veicoli/{id}/trasferimenti`, `PATCH /trasferimenti/{id}/stato` | Cliente (`POST` segnalazioni e `/clienti/segnalazioni`) · Operatore/Admin · CEO (lettura) |
| **Dashboard Staff** (12) | `GET /dashboard/sedi`, `/flotta`, `/fermi`, `/prenotazioni`, `/manutenzioni`, `/trasferimenti`, `/segnalazioni` (`?q=` FTS + ML), `/clienti`, `/operatori`, `GET/POST /dashboard/comunicazioni`, `PATCH /dashboard/comunicazioni/{id}/assegnazione` | Operatore (sua sede) · Admin (`sede_id` obbligatorio su viste sede) · CEO (sola lettura globale) |
| **Foto** (4) | `POST /foto`, `GET /foto`, `GET /foto/{id}`, `DELETE /foto/{id}` | Autenticato (scope proprietà/sede; download autorizzato o signed URL S3) |
| **Admin & Audit** (5) | `GET/POST /admin/utenti`, `PUT/DELETE /admin/utenti/{id}`, `GET /admin/audit` | Admin |
| **Analytics & DAI** (16) | `POST /analytics/kpi/genera`, `GET /analytics/kpi/sede/{id}`, `/kpi/tutte`, `/kpi/overview`, `GET /analytics/kpi-dai/riepilogo`, `GET /analytics/kpi-dai/sede/{id}`, `GET /analytics/previsioni-domanda`, `GET/POST /analytics/previsioni`, `GET /analytics/previsioni/miglior-prezzo`, `POST /analytics/previsioni/importa`, `POST /analytics/classificazioni`, `GET /analytics/classificazioni/pending`, `GET /analytics/classificazioni/{segnalazione_id}`, `PATCH /analytics/classificazioni/{segnalazione_id}/valida`, `POST /analytics/classificazioni/importa` | Operatore (sua sede) · Admin · CEO (lettura) · Cliente (`miglior-prezzo`) |

---

## 5. Esempi verificati di richiesta e risposta JSON

Tutti gli esempi seguenti sono risposte reali dell'API FastAPI sui dati DAI importati.

### 5.1 Autenticazione — `POST /auth/login`
Richiesta (`application/x-www-form-urlencoded`):
```http
POST /auth/login HTTP/1.1
Content-Type: application/x-www-form-urlencoded

username=operatore.lingotto@buby.it&password=<password>
```
Risposta `200 OK`:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "refresh_token": "xK9p...opaco-32-byte"
}
```
*(Se l'account ha MFA attivo: `{"mfa_required": true, "challenge": "<token>"}`, da completare con `POST /auth/login/mfa`.)*

### 5.2 Ricerca veicoli disponibili con tariffe DAI — `GET /veicoli/disponibili`
Richiesta (pubblica):
```http
GET /veicoli/disponibili?sede_id=1&da=2027-01-15T09:00:00&a=2027-01-17T18:00:00&tipo=auto HTTP/1.1
```
Risposta `200 OK` (estratto, 23 veicoli liberi):
```json
[
  {
    "id": 3,
    "sede_id": 1,
    "tipo": "auto",
    "targa": "GM842BD",
    "stato": "disponibile",
    "km": 66750,
    "codice_veicolo": "TOR-03",
    "marca": "Toyota",
    "modello": "Aygo X 1.0",
    "tipologia": "Utilitaria",
    "alimentazione": "Benzina",
    "posti": 4,
    "anno_immatricolazione": 2024,
    "supplemento_km_illimitati_giorno_eur": 10.0,
    "assistenza_stradale_giorno_eur": 15.0,
    "prezzo_giornaliero": 35.0,
    "prezzo_settimanale": 210.0,
    "sconto": true,
    "foto_tipologia_url": "/foto-tipologie/utilitaria.webp"
  }
]
```

### 5.3 Creazione prenotazione — `POST /prenotazioni`
Richiesta (`cliente` o `operatore`/`admin`):
```json
{
  "veicolo_id": 3,
  "inizio": "2027-01-15T09:00:00",
  "fine": "2027-01-17T18:00:00",
  "assistenza_stradale": true,
  "km_illimitati": false
}
```
Risposta `201 Created`:
```json
{
  "id": 11307,
  "veicolo_id": 3,
  "veicolo": { "id": 3, "sede_id": 1, "tipo": "auto", "targa": "GM842BD", "stato": "disponibile", "km": 66750 },
  "cliente_id": 42,
  "inizio": "2027-01-15T09:00:00",
  "fine": "2027-01-17T18:00:00",
  "stato": "confermata",
  "assistenza_stradale": true,
  "km_illimitati": false
}
```
Risposta `409 Conflict` (sovrapposizione con prenotazione, manutenzione o trasferimento):
```json
{
  "detail": "Il veicolo non è disponibile nel periodo richiesto"
}
```

### 5.4 Fermi prioritari e manutenzioni sede — `GET /dashboard/fermi` e `GET /dashboard/manutenzioni`
`GET /dashboard/fermi?sede_id=1` → `200 OK`:
```json
[
  {
    "veicolo": {
      "id": 5,
      "sede_id": 1,
      "tipo": "auto",
      "targa": "GP129LH",
      "stato": "in_manutenzione",
      "km": 60614,
      "codice_veicolo": "TOR-05",
      "marca": "Fiat",
      "modello": "500e",
      "tipologia": "Elettrica",
      "alimentazione": "Elettrico",
      "posti": 4,
      "anno_immatricolazione": 2025
    },
    "priorita": 80,
    "giorni_fermo": 43,
    "motivo": "Manutenzione necessaria"
  }
]
```

`GET /dashboard/manutenzioni?sede_id=1&limit=2` → `200 OK`:
```json
[
  {
    "id": 1526,
    "veicolo_id": 16,
    "veicolo": {
      "id": 16,
      "sede_id": 1,
      "tipo": "furgone",
      "targa": "GN761SP",
      "stato": "in_manutenzione",
      "km": 92778,
      "codice_veicolo": "TOR-16",
      "marca": "Fiat",
      "modello": "Ducato L2H2",
      "tipologia": "Furgone",
      "alimentazione": "Diesel",
      "posti": 3,
      "anno_immatricolazione": 2024
    },
    "descrizione": "guasto meccanico in noleggio",
    "stato": "in_corso",
    "inizio": "2026-11-11T00:00:00",
    "fine": null
  }
]
```

### 5.5 KPI economici DAI — `GET /analytics/kpi-dai/riepilogo` e `GET /analytics/kpi-dai/sede/{sede_id}`
`GET /analytics/kpi-dai/riepilogo` (`admin`, `ceo`) → `200 OK` (5 sedi, ultimo mese importato):
```json
[
  {
    "sede_id": 1,
    "sede_nome": "Torino Lingotto",
    "mese": "2026-11",
    "n_veicoli": 52,
    "noleggi_effettivi": 93,
    "ricavi_eur": 11166.7,
    "tasso_utilizzo": 46.15,
    "giorni_fermo": 23.0,
    "tasso_annullamento": 13.89,
    "valutazione_media": 4.09
  }
]
```

`GET /analytics/kpi-dai/sede/1?limit=2` (`operatore` sua sede, `admin`, `ceo`) → `200 OK`:
```json
[
  {
    "id": 65,
    "sede_id": 1,
    "sede_codice": "TOR",
    "sede_nome": "Torino Lingotto",
    "mese": "2026-11",
    "n_veicoli": 52,
    "noleggi_totali": 108,
    "noleggi_effettivi": 93,
    "ricavi_eur": 11166.7,
    "ricavo_medio_eur": 134.54,
    "giorni_noleggiati": 240.0,
    "giorni_flotta": 520.0,
    "giorni_fermo": 23.0,
    "tasso_utilizzo": 46.15,
    "tasso_utilizzo_netto": 48.29,
    "tasso_annullamento": 13.89,
    "tasso_no_show": 2.78,
    "interventi_manutenzione": 9.0,
    "costo_manutenzione_eur": 4208.68,
    "valutazione_media": 4.09,
    "importato_il": "2026-12-17T16:07:43.923786"
  }
]
```

### 5.6 Previsione domanda settimanale — `GET /analytics/previsioni-domanda`
`GET /analytics/previsioni-domanda?sede_id=1&settimane=4` (`operatore` sua sede, `admin`, `ceo`) → `200 OK`:
```json
[
  {
    "id": 13,
    "sede_id": 1,
    "sede_nome": "Torino Lingotto",
    "tipo_veicolo": "auto",
    "settimana_inizio": "2026-11-09T00:00:00",
    "noleggi_previsti": 35.1,
    "modello_versione": "ridge_v1",
    "importato_il": "2026-12-17T16:07:43.929785"
  }
]
```

### 5.7 Previsioni prezzo dinamico — `GET /analytics/previsioni` e `GET /analytics/previsioni/miglior-prezzo`
`GET /analytics/previsioni/miglior-prezzo?sede_id=1&veicolo_tipo=auto&data_inizio=2026-11-10T09:00:00&data_fine=2026-11-12T18:00:00` → `200 OK` (restituisce `null` se nessuna finestra copre il periodo richiesto):
```json
{
  "sede_id": 1,
  "veicolo_tipo": "auto",
  "data_inizio": "2026-11-09T00:00:00",
  "data_fine": "2026-11-15T23:59:59",
  "prezzo_giornaliero_previsto": 51.94,
  "prezzo_settimanale_previsto": 311.63,
  "confidence_score": 0.9134,
  "modello_utilizzato": "ridge_pricing_v1",
  "features_input": {
    "noleggi_previsti": "35.1",
    "domanda_media_storica": "34.94",
    "fattore_stagionale": "0.85",
    "fattore_domanda": "1.0007",
    "tariffa_base_giorno_eur": "51.9"
  },
  "id": 13,
  "creato_il": "2026-12-17T16:07:43.692623",
  "aggiornato_il": "2026-12-17T16:07:43.692623"
}
```

### 5.8 Segnalazioni e classificazioni NLP — `/veicoli/{id}/segnalazioni` e `/analytics/classificazioni/*`
`GET /veicoli/1/segnalazioni?q=km` (`operatore` sua sede, `admin`, `ceo`) → `200 OK`:
```json
[
  {
    "id": 2697,
    "veicolo_id": 1,
    "cliente_id": 2540,
    "categoria": "altro",
    "testo": "Gentile Buby Rent, Quanti km sono inclusi nella tariffa giornaliera e quanto costano quelli extra? Massimo Cerutti",
    "creato_il": "2026-10-16T04:42:00",
    "foto_ids": []
  }
]
```

`GET /analytics/classificazioni/pending?limit=2` (ordinate per `confidence_score` crescente per prioritizzare la revisione umana) → `200 OK`:
```json
[
  {
    "segnalazione_id": 1847,
    "categoria_prevista": "altro",
    "urgenza_prevista": "bassa",
    "confidence_score": 0.1223,
    "modello_utilizzato": "tfidf_logreg_v1",
    "features_estratte": {
      "categoria_dettagliata": "ritardo_riconsegna",
      "sintesi": "L'autonomia reale e' molto meno di quella indicata: ho 8% e ono a Arona, dove carico?"
    },
    "id": 1847,
    "creato_il": "2026-12-17T16:07:43.847783",
    "validato_da": null,
    "validato_il": null,
    "categoria_reale": null
  }
]
```

`GET /analytics/classificazioni/1` → `200 OK`:
```json
{
  "segnalazione_id": 1,
  "categoria_prevista": "altro",
  "urgenza_prevista": "bassa",
  "confidence_score": 0.9139,
  "modello_utilizzato": "tfidf_logreg_v1",
  "features_estratte": {
    "categoria_dettagliata": "richiesta_info",
    "sintesi": "Ho la patente da 1 anno, posso noleggiare un'auto?"
  },
  "id": 1,
  "creato_il": "2026-12-17T16:07:43.845785",
  "validato_da": null,
  "validato_il": null,
  "categoria_reale": null
}
```

`PATCH /analytics/classificazioni/1847/valida` (`operatore`, `admin`):
```json
{
  "categoria_reale": "guasto",
  "urgenza_reale": "alta"
}
```
Risposta `200 OK`: aggiorna `validato_da`, `validato_il`, `categoria_reale`, `urgenza_prevista` e rimuove la voce da `/pending`.
