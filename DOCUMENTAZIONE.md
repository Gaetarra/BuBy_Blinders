# Buby Rent – Documentazione tecnica (ruolo WSA)

Progetto Laboratorio Integrato · ITS Academy ICT Piemonte · Caso 3: Trasporti con noleggi

Applicazione web per prenotare e gestire il noleggio di auto, furgoni ed e-bike su più sedi, con un'area operatore per flotta, manutenzioni e trasferimenti. Usa i dati preparati dal team Data Analyst e AI Specialist (DAI) e ospita le loro componenti: previsione della domanda per sede e classificazione di danni e richieste di assistenza.

## Indice

1. [Scadenze](#1-scadenze)
2. [Come funziona un noleggio](#2-come-funziona-un-noleggio)
3. [Utenti e requisiti](#3-utenti-e-requisiti)
4. [Architettura](#4-architettura)
5. [Modello dati](#5-modello-dati)
6. [Logica di disponibilità](#6-logica-di-disponibilità)
7. [Autenticazione e autorizzazione](#7-autenticazione-e-autorizzazione)
8. [Protezione dei dati e GDPR](#8-protezione-dei-dati-e-gdpr)
9. [API REST](#9-api-rest)
10. [Struttura del repository](#10-struttura-del-repository)
11. [Installazione e avvio](#11-installazione-e-avvio)
12. [Stato attuale e da fare](#12-stato-attuale-e-da-fare)
13. [Piano di lavoro](#13-piano-di-lavoro)
14. [Consegne e valutazione](#14-consegne-e-valutazione)
15. [Rischi e attenzioni](#15-rischi-e-attenzioni)

---

## 1. Scadenze

| Data | Evento |
| --- | --- |
| 26 ottobre 2026 | Kickoff con il cliente: requisiti e formazione dei team |
| Seconda settimana | Definizione del contratto dati con il team DAI (sviluppo con dati mock) |
| 20 novembre 2026 | SAL 1: analisi, schema dati e contratto API. Schema e contratto vengono congelati |
| Settimane finali | Integrazione con i dati reali, test e rilascio |
| 22 gennaio 2027 | Presentazione finale al cliente (proroga dell'11 gennaio) |

Ogni settimana i team leader inviano al cliente un breve stato scritto.

## 2. Come funziona un noleggio

Un noleggio ruota attorno a un veicolo che passa da uno stato all'altro. Il backend deve modellare questo ciclo.

1. **Ricerca**: il cliente sceglie sede, date e tipo di veicolo e vede solo i mezzi liberi nel periodo.
2. **Prenotazione**: preventivo (tariffa, extra, cauzione) e conferma.
3. **Ritiro (check-in)**: verifica di documenti e patente, contratto, registrazione di km, carburante o batteria e foto dello stato del mezzo.
4. **Noleggio in corso**: eventuali proroghe o segnalazioni di problemi.
5. **Riconsegna (check-out)**: nuovo controllo, km percorsi, danni, ritardi e penali. Il confronto con le foto del ritiro stabilisce le responsabilità.
6. **Chiusura**: fatturazione e restituzione della cauzione.
7. **Post-noleggio**: pulizia e, se serve, manutenzione. Il veicolo torna disponibile solo quando è di nuovo idoneo.

**Stati del veicolo**: `disponibile`, `prenotato`, `noleggiato`, `in_manutenzione`, `danneggiato`, `in_trasferimento`. Il trasferimento tra sedi è un punto chiave del caso, perché la flotta non è sempre dove serve.

**Stati della prenotazione**: `richiesta`, `confermata`, `in_corso`, `conclusa`, `annullata`.

```mermaid
stateDiagram-v2
    [*] --> disponibile
    disponibile --> prenotato
    prenotato --> noleggiato : check-in
    noleggiato --> disponibile : check-out OK
    noleggiato --> danneggiato : check-out con danni
    danneggiato --> in_manutenzione
    disponibile --> in_manutenzione
    in_manutenzione --> disponibile
    disponibile --> in_trasferimento
    in_trasferimento --> disponibile
```

## 3. Utenti e requisiti

**Ruoli**

- **Cliente** (privato o azienda): cerca, prenota, consulta i propri noleggi, segnala un problema.
- **Operatore di sede**: gestisce flotta, check-in e check-out, manutenzioni e trasferimenti della propria sede.
- **CEO**: vede dashboard e comunicazioni di tutte le sedi in sola lettura.
- **Admin**: vede tutte le sedi, gestisce utenti, tariffe e sedi. Può consultare il database PostgreSQL in sola lettura tramite pgAdmin, senza permessi di scrittura.

**Area cliente**

- Ricerca per sede, date e tipo di veicolo, con soli mezzi disponibili.
- Preventivo e conferma della prenotazione.
- Elenco dei propri noleggi, con annullamento e proroga.
- Segnalazione di guasti o danni in testo libero.

**Area operatore**

- Calendario e stato della flotta per sede.
- Check-in e check-out con km, carburante o batteria e foto.
- Gestione di segnalazioni, manutenzioni e fermi.
- Trasferimenti di veicoli tra sedi.
- Dashboard con utilizzo della flotta, previsione di domanda e giorni di fermo.

## 4. Architettura

Stack scelto: **Python con FastAPI**, **PostgreSQL**, **Docker Compose**. Il backend è unico e in un solo linguaggio, così condivide codice e librerie con le componenti Python del team DAI. k3s non è usato: risolve problemi di scala e alta disponibilità che il progetto non ha, e si può citare come evoluzione futura.

```mermaid
flowchart LR
    U[Browser<br/>utenti] --> F
    subgraph DC[Docker Compose]
        F[frontend<br/>React] --> A[api<br/>FastAPI]
        A --> D[(db<br/>PostgreSQL)]
        A --> M[Modulo DAI<br/>ML e import]
        D --- V[(Volume<br/>pgdata)]
    end
    X[File DAI<br/>CSV, modelli] --> M
```

| Servizio | Tecnologia | Porta | Note |
| --- | --- | --- | --- |
| `frontend` | React/TanStack (Nitro su Node.js) | 3000 | Login, dashboard staff/CEO e area cliente completa (5 rotte) |
| `api` | FastAPI | 8000 | Documentazione OpenAPI su `/docs` |
| `db` | PostgreSQL 16 | 5432 (interna) | Dati su volume persistente `pgdata` |
| `pgadmin` | pgAdmin 4 | 8080 | Console DB per l'admin, ruolo di sola lettura |
| `db` (init) | script `db/init` | – | Crea il ruolo di sola lettura alla prima inizializzazione |
| Modulo DAI | Python, dentro `api` o servizio separato | – | Previsioni e classificazione; i file di output del team DAI vengono importati |

## 5. Modello dati

```mermaid
erDiagram
    SEDE ||--o{ VEICOLO : ospita
    VEICOLO ||--o{ PRENOTAZIONE : riceve
    CLIENTE ||--o{ PRENOTAZIONE : effettua
    PRENOTAZIONE ||--o{ ISPEZIONE : ha
    VEICOLO ||--o{ SEGNALAZIONE : genera
    SEGNALAZIONE ||--o| MANUTENZIONE : porta_a
    VEICOLO ||--o{ MANUTENZIONE : subisce
    SEDE {
        int id PK
        string nome
        string citta
    }
    VEICOLO {
        int id PK
        int sede_id FK
        string tipo
        string targa
        string stato
        int km
    }
    CLIENTE {
        int id PK
        string tipo
        string nome
        string email
    }
    PRENOTAZIONE {
        int id PK
        int veicolo_id FK
        int cliente_id FK
        datetime inizio
        datetime fine
        string stato
        bool assistenza_stradale
        bool km_illimitati
    }
    ISPEZIONE {
        int id PK
        int prenotazione_id FK
        string fase
        int km
    }
    SEGNALAZIONE {
        int id PK
        int veicolo_id FK
        string testo
        string categoria
    }
    MANUTENZIONE {
        int id PK
        int veicolo_id FK
        datetime inizio
        datetime fine
    }
```

Implementate nel codice: `Sede`, `Veicolo` (con `codice_tariffa` opzionale), `Tariffa` (tariffa DAI, sede, categoria, periodo di validità e supplemento per km illimitati), `Cliente` (nome ed email cifrati, `email_idx`, `anonimizzato_il`), `Prenotazione` (opzioni assistenza stradale e km illimitati), `Utente` (email cifrata, `email_idx`, password_hash, ruolo, collegamento opzionale a `Cliente` e a `Sede`, `privacy_versione`, `privacy_accettata_il`), `Ispezione`, `Segnalazione`, `Manutenzione` e `Trasferimento`. Utente e i campi di protezione dati non sono nel diagramma per semplicità; la cifratura è descritta nella sezione 8. Le tariffe vengono caricate da `dai/export_app/tariffe.csv` e associate ai veicoli tramite `dai/files/flotta_con_tariffe.csv`; le tariffe specifiche per sede prevalgono su quelle generiche.

## 6. Logica di disponibilità

Un veicolo è prenotabile in un periodo solo se:

- il suo stato non è `in_manutenzione`, `danneggiato` o `in_trasferimento`;
- non ha noleggi `in_corso` con data di fine già scaduta (mezzo non ancora rientrato con check-out);
- se è in stato `noleggiato` deve avere un noleggio `in_corso` con fine futura certa (altrimenti è bloccato su tutte le date finché non rientra); analogamente, se è in stato `prenotato` deve avere una prenotazione attiva con fine futura certa;
- non ha prenotazioni attive (`richiesta`, `confermata`, `in_corso`) che si sovrappongono al periodo.

Due periodi A e B si sovrappongono quando `inizio_A < fine_B` e `fine_A > inizio_B`. `GET /veicoli/disponibili` verifica l'intervallo (`422` se `a <= da`) e normalizza le date in UTC senza fuso; nella ricerca cliente il form include data e ora di ritiro/riconsegna (default `09:00` e `18:00`) e il calcolo dei giorni di noleggio è allineato tra frontend e backend a scatti di 24 ore arrotondati per eccesso (`ceil`).

Per evitare doppie prenotazioni simultanee, `POST /prenotazioni` blocca la riga del veicolo (`SELECT ... FOR UPDATE`) all'interno della transazione: due richieste sullo stesso mezzo si accodano e la seconda trova la sovrapposizione e riceve `409`.

Nel form cliente l'RC Auto è obbligatoria e inclusa nel prezzo base. Assistenza stradale e km illimitati sono selezionabili singolarmente; il supplemento km giornaliero viene letto dalla tariffa DAI valida per veicolo, sede e intero periodo. Se un extra è selezionato ma la relativa tariffa non è disponibile, la conferma è bloccata anche lato API. Il CSV attuale non definisce una tariffa per l'assistenza stradale; per le e-bike il supplemento km illimitati è vuoto.

La creazione di una manutenzione attiva o di un trasferimento imposta lo stato bloccante del veicolo. Anche la disponibilità temporale su manutenzioni e trasferimenti pianificati è integrata nel controllo condiviso (`availability.ha_impegni_pianificati`), usato da `GET /veicoli/disponibili`, `POST /prenotazioni` e `POST /prenotazioni/{id}/proroga`.

## 7. Autenticazione e autorizzazione

L'API usa token **JWT** (JSON Web Token) firmati con HS256. Il cliente fa login una volta, riceve un token e lo invia in ogni richiesta protetta nell'header `Authorization: Bearer <token>`.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant D as Database
    B->>A: POST /auth/login (email, password)
    A->>D: cerca utente, verifica hash bcrypt
    A-->>B: access_token (JWT, scade dopo 60 min)
    B->>A: GET /prenotazioni + Bearer token
    A->>A: verifica firma e scadenza
    A->>D: carica utente e ruolo
    A-->>B: dati consentiti al ruolo
```

**Password**: salvate solo come hash bcrypt, mai in chiaro. Lunghezza minima 8 caratteri, massima 72 (limite di bcrypt).

**Token**: contiene `sub` (id utente), `ruolo`, `iat` e `exp`. Viene rifiutato con `401` se scaduto, alterato, firmato con un'altra chiave o malformato. Durata configurabile con `ACCESS_TOKEN_MINUTES` (default 60).

**Ruolo**: il ruolo che conta viene letto dal database a ogni richiesta, non dal token. Se un utente cambia ruolo o viene eliminato, l'effetto è immediato.

**Login**: le credenziali errate e l'email inesistente danno la stessa risposta `401`, e il tempo di risposta è simile, per non rivelare quali email sono registrate.

**Registrazione**: `POST /auth/register` crea sempre un utente con ruolo `cliente` (e la relativa anagrafica `Cliente`). Richiede `accetta_privacy: true`: versione dell'informativa e data di accettazione vengono salvate. Operatori e admin non si auto-registrano: vengono creati dall'amministratore, oggi dal seed con le password prese da variabili d'ambiente.

**Permessi per ruolo**

| Azione | Pubblico | Cliente | Operatore | Admin |
| --- | --- | --- | --- | --- |
| Cercare veicoli disponibili | sì | sì | sì | sì |
| Registrarsi, fare login | sì | sì | sì | sì |
| Creare una prenotazione | no | solo per sé | per qualsiasi cliente | per qualsiasi cliente |
| Vedere le prenotazioni | no | solo le proprie | tutte | tutte |
| Cambiare lo stato di un veicolo | no | no | solo della propria sede | tutti |
| Vedere le comunicazioni interne | no | no | solo la propria sede e le note non smistate | tutte (anche CEO) |
| Creare o assegnare comunicazioni | no | no | creano per la propria sede e prendono in carico | creano e assegnano |

Il CEO è in sola lettura: vede dashboard e comunicazioni di tutte le sedi, ma non crea, assegna o modifica. L'admin consulta il database in sola lettura da pgAdmin, fuori dall'applicazione.

**Nel codice**: `utente_corrente` (in `deps.py`) valida il token e restituisce l'utente; `richiedi_ruoli("operatore", "admin")` protegge un endpoint per ruolo. Esempio:

```python
@router.patch("/{veicolo_id}/stato")
def cambia_stato(..., utente: Utente = Depends(richiedi_ruoli("operatore", "admin"))):
    ...
```

L'autenticazione usa solo JWT proprietario HS256 con refresh token Redis. Supabase è stato rimosso.

**Configurazione** (file `.env`):

| Variabile | Uso |
| --- | --- |
| `SECRET_KEY` | Chiave di firma dei token JWT. Genera: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `ACCESS_TOKEN_MINUTES` | Durata access token (default 60) |
| `ENVIRONMENT` | `development` o `production`. In `production` le chiavi di sviluppo bloccano l'avvio |
| `CORS_ORIGINS` | Origini browser autorizzate, separate da virgola; inserire l'URL esatto del preview Lovable, senza wildcard |
| `VITE_API_URL` | URL API inserito nel bundle frontend; Compose usa `http://localhost:8000` |
| `ENCRYPTION_KEYS` | Chiavi di cifratura dei dati personali (vedi sezione 8) |
| `BLIND_INDEX_KEY` | Chiave dell'impronta per cercare l'email (vedi sezione 8) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Admin di prova creato al primo avvio |
| `OPERATORE_PASSWORD` | Password dell'operatore di prova (`operatore.lingotto@buby.it`, sede 1) |
| `CEO_EMAIL`, `CEO_PASSWORD` | Account CEO di prova globale in sola lettura |
| `SMTP_HOST`, `SMTP_PORT` | Server SMTP usato dal worker email |
| `MAIL_FROM` | Mittente delle email applicative |
| `POLL_SECONDS` | Intervallo di polling del worker |
| `REDIS_URL` | URL Redis per refresh token e blacklist (es. `redis://redis:6379`) |

**Refresh token (Redis)**: l'autenticazione locale ora usa refresh token opachi (32 byte, URL-safe) salvati in Redis con TTL 30 giorni. Login restituisce `access_token` (JWT HS256, 60 min, claim `jti`) e `refresh_token`. Endpoint:
- `POST /auth/refresh` con `{refresh_token}` → ruota il refresh token, restituisce nuovi access + refresh token
- `POST /auth/logout` → revoca tutti i refresh token dell'utente e mette l'access token corrente in blacklist Redis (`blacklist:{jti}` TTL = tempo residuo)

Il middleware `utente_corrente` verifica la blacklist ad ogni richiesta (se `jti` in blacklist → `401`). Logout lato server è ora supportato.

Supabase è stato rimosso: l'autenticazione usa solo JWT proprietario HS256 con refresh token Redis.

## 8. Protezione dei dati e GDPR

> Questa sezione descrive le misure tecniche implementate e una checklist di lavoro. Non è consulenza legale: basi giuridiche, informativa, periodi di conservazione e ruoli (titolare, responsabile) vanno concordati con il referente privacy di Buby Group. I dati del laboratorio sono sintetici, quindi il GDPR non si applica al dataset; restano personali le email vere che un utente inserisce registrandosi alla demo. Le misure qui sotto sono implementate perché l'applicazione sia pronta per dati reali, e il documento di progetto chiede di curare anonimizzazione e GDPR. Le voci puramente organizzative della checklist 8.4 (registro dei trattamenti, procedura per le violazioni, informativa) sono indicate come necessarie in produzione, non vanno prodotte per la demo.

### 8.1 Cosa è protetto e come

| Dato | Misura | Note |
| --- | --- | --- |
| Password | Hash bcrypt | Non è cifratura: non si può risalire alla password |
| Nome ed email del cliente | Cifrati nel database (Fernet: AES-128-CBC con firma HMAC-SHA256) | Cifratura a livello applicativo: chi legge il database o un backup vede solo testo cifrato |
| Email di login (utenti) | Cifrata, più impronta HMAC-SHA256 | L'impronta (blind index) permette login e controllo dei duplicati senza salvare l'email in chiaro |
| Dati in transito | HTTPS | Da configurare con un reverse proxy; su HTTP i dati viaggiano in chiaro |
| Disco, volume e backup del database | Cifratura a livello di infrastruttura | Fuori dal codice: da attivare dove si fa il deploy |
| Targa, km, date e stato delle prenotazioni | Non cifrati | Servono alle query (per esempio le sovrapposizioni). Restano personali solo tramite `cliente_id`, che senza nome ed email non identifica nessuno da solo |

```mermaid
flowchart LR
    B[Browser] -->|HTTPS| A[API FastAPI]
    K[Chiavi in .env<br/>fuori dal database] -.-> A
    A -->|"nome ed email cifrati<br/>+ impronta HMAC dell'email"| D[(PostgreSQL)]
    D -->|solo testo cifrato| A
```

**Come funziona nel codice**

- `crypto.py`: cifra e decifra con Fernet e calcola l'impronta HMAC.
- `encrypted_types.py`: il tipo di colonna `StringaCifrata` cifra in scrittura e decifra in lettura, quindi il resto del codice usa `cliente.nome` e `cliente.email` come testo normale.
- `models.py`: ogni volta che si assegna l'email, l'impronta `email_idx` viene ricalcolata in automatico. L'unicità e le ricerche usano `email_idx`, non l'email.

**Limiti della cifratura**

- Protegge da fughe del database e dei backup, non da un'applicazione compromessa: l'API possiede le chiavi.
- Non sostituisce il controllo degli accessi (sezione 7).
- I campi cifrati non si possono cercare per parte di testo né ordinare: l'email si trova solo con corrispondenza esatta, il nome non si cerca nel database.
- Se si perdono le chiavi, i dati sono irrecuperabili.

### 8.2 Gestione delle chiavi

| Chiave | Uso | Se viene esposta |
| --- | --- | --- |
| `ENCRYPTION_KEYS` | Cifra e decifra nomi ed email | Chi ha anche il database legge i dati personali |
| `BLIND_INDEX_KEY` | Impronta delle email | Si possono verificare elenchi di email candidate |
| `SECRET_KEY` | Firma dei token JWT | Si possono falsificare i token |

Regole:

- Le tre chiavi sono diverse tra loro, generate con i comandi in `.env.example`, e stanno solo in `.env` o in un gestore di segreti, mai nel repository né nei log.
- Va fatto un **backup separato** delle chiavi, non insieme al backup del database.
- Con `ENVIRONMENT=production` l'API non parte se usa le chiavi di sviluppo.
- In un deploy reale conviene un gestore di segreti (per esempio quello del cloud scelto) al posto del file `.env`.
- Cambiare `BLIND_INDEX_KEY` invalida tutte le impronte: dopo il cambio vanno ricalcolate, altrimenti nessuno riesce più a fare login. Va quindi scelta una volta e non ruotata alla leggera.

**Rotazione di `ENCRYPTION_KEYS`** (la prima chiave cifra, tutte decifrano):

1. Genera una nuova chiave Fernet.
2. Mettila prima delle altre: `ENCRYPTION_KEYS=NUOVA,VECCHIA`, poi riavvia l'API.
3. Esegui `docker compose exec api python -m app.rotate_keys`: ricifra tutte le righe con la chiave nuova.
4. Togli la chiave vecchia da `ENCRYPTION_KEYS`.

### 8.3 Diritti degli interessati

| Diritto | Articolo GDPR | Endpoint | Comportamento |
| --- | --- | --- | --- |
| Accesso e portabilità | 15 e 20 | `GET /auth/me/dati` | Tutti i dati dell'utente in JSON: account, anagrafica, prenotazioni, versione dell'informativa accettata |
| Rettifica | 16 | `PATCH /auth/me` | Il cliente corregge il proprio nome |
| Cancellazione | 17 | `DELETE /auth/me` | Elimina l'account e anonimizza l'anagrafica; vedi sotto |

**Come funziona la cancellazione**: l'account viene eliminato, il nome diventa "Utente eliminato" e l'email diventa un valore anonimo (`eliminato-<id>@anonimo.invalid`). Le prenotazioni restano, ormai senza dati identificativi, perché contratti e fatture vanno conservati per obblighi di legge: l'art. 17, par. 3, lett. b) esclude la cancellazione quando il trattamento serve a adempiere un obbligo legale. Per le scritture contabili il periodo tipico in Italia è di 10 anni, da confermare con il cliente. Se il cliente ha prenotazioni attive la richiesta è rifiutata (`409`). Dopo la cancellazione l'email si può registrare di nuovo.

**Consenso e informativa**: per un noleggio la base giuridica del trattamento è di norma l'esecuzione del contratto, non il consenso. La registrazione richiede comunque di accettare l'informativa privacy e salva `privacy_versione` e `privacy_accettata_il`, come prova di quale testo l'utente ha visto. Il testo dell'informativa (art. 13) va fornito dal cliente e mostrato nel frontend.

### 8.4 Checklist di conformità

| Principio o obbligo | Stato | Cosa resta da fare |
| --- | --- | --- |
| Minimizzazione (art. 5): raccogliere solo il necessario | Fatto per ora | Raccolti nome, email e tipo cliente. Per patente e documenti, valutare se serve davvero conservarli dopo il ritiro |
| Cifratura e pseudonimizzazione (art. 32) | In parte | Nome ed email cifrati. Da aggiungere ai nuovi campi personali (telefono, patente, testo delle segnalazioni) quando si implementano |
| Diritti degli interessati (artt. 15-17, 20) | Fatto | Mancano limitazione e opposizione (artt. 18 e 21), da gestire anche in via organizzativa |
| Limitazione della conservazione (art. 5) | Fatto (tecnico) | Job giornaliero nel worker (`services/retention.py`) + CLI `python -m app.retention`; i periodi definitivi vanno confermati con il cliente |
| Privacy by design e by default (art. 25) | In parte | Ruoli e permessi minimi già presenti; verificare ogni nuovo endpoint |
| Informativa privacy (art. 13) | Da fare | Testo dal cliente, da mostrare in registrazione |
| Registro dei trattamenti (art. 30) | Da fare | Documento a cura del titolare, con il supporto del team |
| Responsabili e riservatezza (art. 28, NDA) | Da fare | Richiesto dal documento di progetto: accordo con il cliente prima di ricevere dati reali |
| Violazioni dei dati (artt. 33-34) | Da fare | Scrivere una procedura: la notifica al Garante va fatta entro 72 ore dalla scoperta, se c'è rischio per gli interessati |
| Log degli accessi ai dati personali | Fatto | `AccessLog` partizionato per mese su PostgreSQL + `GET /admin/audit` senza dati personali nei log |
| Dati verso il team DAI | Fatto | Export inverso pseudonimizzato (`python -m app.export_dai`: `cliente_id` al posto di nome/email) + scrubber PII verificato a 0 residui nel notebook `05` |
| Test | Fatto | Usare solo dati fittizi in sviluppo e nella demo |

**Riferimenti**

- [Art. 32 GDPR – Sicurezza del trattamento](https://gdpr-text.com/it/read/article-32/): cita la pseudonimizzazione e la cifratura tra le misure da considerare.
- [Le misure di sicurezza nel GDPR (Cybersecurity360)](https://www.cybersecurity360.it/legal/privacy-dati-personali/le-misure-di-sicurezza-nel-gdpr-quali-sono-come-applicarle-costi-di-attuazione/): il GDPR non impone misure specifiche, ma richiede misure adeguate al rischio; difficile giustificare l'assenza di quelle di base.

### 8.5 Effetti sul database e sui dati esistenti

- Lo schema è gestito con migrazioni versionate **Alembic** (`alembic upgrade head`, 18 revisioni, eseguito automaticamente all'avvio container); usare `docker compose down -v` solo per reset completi o dopo rotazione delle password di seed.
- Un database creato con una chiave non si legge con un'altra: tieni stabile `ENCRYPTION_KEYS` tra un avvio e l'altro.

## 9. API REST

**Implementati**

| Metodo | Endpoint | Accesso | Descrizione |
| --- | --- | --- | --- |
| GET | `/health` | pubblico | Stato del servizio |
| POST | `/auth/register` | pubblico | Registra un cliente. Richiede `accetta_privacy: true`. `409` se l'email esiste, `422` se i dati non sono validi |
| POST | `/auth/login` | pubblico | Form con `username` (email) e `password`. Restituisce `access_token` e `refresh_token`. `401` se errati |
| POST | `/auth/refresh` | autenticato | Rinnova access token usando refresh token (ruota il refresh token). Restituisce nuovi `access_token` e `refresh_token`. `401` se refresh token non valido/scaduto |
| POST | `/auth/logout` | autenticato | Revoca tutti i refresh token dell'utente e mette l'access token corrente in blacklist. `204` |
| GET | `/auth/me` | autenticato | Profilo dell'utente corrente |
| PATCH | `/auth/me` | cliente | Rettifica il proprio nome (art. 16 GDPR) |
| GET | `/auth/me/dati` | autenticato | Esporta tutti i propri dati personali in JSON (artt. 15 e 20 GDPR) |
| DELETE | `/auth/me` | cliente | Cancella l'account e anonimizza l'anagrafica (art. 17 GDPR). `409` con prenotazioni attive |
| GET | `/veicoli/disponibili?sede_id=&da=&a=&tipo=` | pubblico | Veicoli liberi nel periodo con metadati (`codice_veicolo`, `marca`, `modello`, `tipologia`, `alimentazione`, `posti`, `anno_immatricolazione`), prezzi dalla tariffa DAI (`prezzo_giornaliero`, `prezzo_settimanale`, `sconto`) e supplementi (`km_illimitati`, `assistenza_stradale`) se la tariffa valida li definisce. `da` e `a` in formato ISO 8601 |
| PATCH | `/veicoli/{id}/stato` | operatore, admin | Cambia lo stato. L'operatore solo nella propria sede. `403`, `404`, `422` |
| POST | `/veicoli/{id}/rientro-servizio` | operatore, admin | Riporta il veicolo a `disponibile` e chiude le manutenzioni aperte; l'operatore solo nella propria sede |
| POST | `/prenotazioni` | autenticato | Crea una prenotazione e restituisce i dati veicolo e le opzioni `assistenza_stradale` e `km_illimitati`. `422` se l'extra selezionato non ha una tariffa configurata |
| GET | `/prenotazioni?cliente_id=` | autenticato | Il cliente vede le proprie, operatore e admin tutte, con i dati del veicolo. Dalla più recente |
| POST | `/prenotazioni/{id}/annulla` | cliente | Annulla una propria prenotazione `richiesta` o `confermata`. `404` se non propria/non trovata, `409` se lo stato non è annullabile |
| POST | `/prenotazioni/{id}/proroga` | cliente (proprie), operatore (sede), admin | Proroga la data di riconsegna (`nuova_fine > fine`) su prenotazione `confermata` o `in_corso` con lock `FOR UPDATE`, controllo sovrapposizioni/impegni in `availability.py`, ricalcolo supplementi e email in coda. `403` CEO, `404` non propria, `409` conflitto/stato, `422` data non valida |
| GET | `/dashboard/flotta?sede_id=&stato_veicolo=&stato_prenotazione=` | operatore, admin, ceo | Riepilogo e lista flotta con filtri; l'operatore è limitato alla propria sede, l'admin deve indicare la sede, il CEO vede tutto |
| GET | `/dashboard/comunicazioni` | operatore, admin, ceo | Coda delle comunicazioni interne; l'operatore vede la propria sede e le note non smistate |
| POST | `/dashboard/comunicazioni` | operatore, admin | Crea una nota interna, collegabile a veicolo/sede e assegnabile a un operatore |
| PATCH | `/dashboard/comunicazioni/{id}/assegnazione?assegnato_a_id=` | operatore, admin | Assegna la nota a un operatore; senza `assegnato_a_id` la riapre |
| GET | `/dashboard/operatori` | admin, ceo | Elenco degli operatori per l'assegnazione |
| GET | `/dashboard/sedi` | operatore (solo la propria), admin, ceo | Elenco delle sedi con gli ID effettivi del database, per i filtri e i nomi in dashboard |
| GET | `/dashboard/fermi` | operatore, admin, ceo | Veicoli in manutenzione o danneggiati con priorità e giorni di fermo; stesso filtro per sede di `/dashboard/flotta` |
| GET | `/dashboard/prenotazioni?sede_id=&stato=&limit=` | operatore, admin, ceo | Elenco prenotazioni della sede (anche storiche: `conclusa`, `annullata`), con filtro stato opzionale e dati del veicolo; stesso perimetro di sede di `/dashboard/flotta` |
| GET | `/dashboard/manutenzioni?sede_id=&stato=&limit=` | operatore, admin, ceo | Elenco manutenzioni dei veicoli della sede con filtro stato opzionale e dati del veicolo; stesso perimetro di sede di `/dashboard/flotta` |
| GET | `/dashboard/trasferimenti?sede_id=&stato=&limit=` | operatore, admin, ceo | Elenco trasferimenti in uscita e in arrivo per la sede con filtro stato opzionale e dati del veicolo; stesso perimetro di sede di `/dashboard/flotta` |
| GET | `/dashboard/segnalazioni?sede_id=&q=&categoria=&solo_pending=&limit=` | operatore, admin, ceo | Elenco segnalazioni per sede con ricerca testuale (`?q=` full-text PostgreSQL GIN), filtro categoria, filtro classificazioni ML da validare (`solo_pending`) e classificazione ML allegata; stesso perimetro di sede di `/dashboard/flotta` |
| GET | `/dashboard/clienti` | operatore, admin, ceo | Elenco degli ID cliente per creare prenotazioni per conto terzi; non restituisce nome o email |
| POST | `/prenotazioni/{id}/checkin` | operatore, admin | Registra ispezione di ritiro (km, carburante/batteria, URL foto e note), avvia il noleggio |
| POST | `/prenotazioni/{id}/checkout` | operatore, admin | Registra ispezione di riconsegna e chiude il noleggio; se `danni_rilevati` è true, crea una segnalazione e blocca il veicolo |
| GET | `/prenotazioni/{id}/ispezioni` | operatore, admin | Elenca le ispezioni; l'operatore deve appartenere alla sede del veicolo |
| GET, POST | `/veicoli/{id}/segnalazioni` | operatore, admin; creazione anche cliente autenticato | Consultazione per la sede (GET ammette `?q=` ricerca full-text su PostgreSQL) o inserimento di una segnalazione con classificazione ML live (`tfidf_logreg_rag_knn_v1`) |
| GET, POST | `/veicoli/{id}/manutenzioni` | operatore, admin | Consulta o registra manutenzioni e aggiorna lo stato del veicolo |
| GET, POST | `/veicoli/{id}/trasferimenti` | operatore, admin | Consulta o programma un trasferimento tra sedi |
| PATCH | `/trasferimenti/{id}/stato?stato=` | operatore, admin | Aggiorna il trasferimento; al completamento sposta il veicolo alla sede di destinazione |

Tutti gli endpoint protetti rispondono `401` senza token valido e `403` se il ruolo non basta.

Le richieste HTTP dell'API vengono registrate in `buby-rent/logs/api.log` con ID richiesta, metodo, percorso senza query string, status HTTP, durata e tipo dell'eventuale eccezione non gestita. I log ruotano a 10 MB e mantengono cinque file precedenti. Body, query string, header di autenticazione e messaggi delle eccezioni non vengono registrati. L'header `X-Request-ID` permette di correlare una risposta con la riga di log; questo log tecnico non sostituisce il previsto audit nominativo degli accessi ai dati personali.

Esempio di login e prenotazione:

```bash
curl -X POST http://localhost:8000/auth/login \
  -d "username=anna@example.com&password=password123"
# {"access_token": "eyJ...", "token_type": "bearer", "refresh_token": "abc..."}

curl -X POST http://localhost:8000/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token": "abc..."}'
# {"access_token": "eyJ...", "token_type": "bearer", "refresh_token": "xyz..."}

curl -X POST http://localhost:8000/auth/logout \
  -H "Authorization: Bearer eyJ..." \
  -H "Content-Type: application/json"
# {"detail": "Logout effettuato"}

curl -X POST http://localhost:8000/prenotazioni \
  -H "Authorization: Bearer eyJ..." \
  -H "Content-Type: application/json" \
  -d '{"veicolo_id": 1, "inizio": "2026-11-10T09:00:00", "fine": "2026-11-12T09:00:00", "assistenza_stradale": true, "km_illimitati": false}'
```

Per un cliente, `cliente_id` si ricava dal token e non va inviato. Operatori e admin lo devono indicare. Le opzioni si inviano come booleani (`assistenza_stradale`, `km_illimitati`); le scelte vengono salvate nella prenotazione. Il km illimitato è confermabile solo quando il CSV contiene un supplemento valido per il veicolo e per tutto il periodo.

**Endpoint aggiunti dopo il SAL 1** (contratto dati del 20/11 rispettato, solo esteso in modo retrocompatibile):

| Metodo | Endpoint | Accesso | Descrizione |
| --- | --- | --- | --- |
| GET/POST | `/veicoli/{id}/segnalazioni` | staff; creazione anche cliente | Consultazione/inserimento segnalazioni; GET con `?q=` full-text (tsvector 'italian' + GIN, migrazione `c3f8`); POST con `foto_ids` (max 5, link in `segnalazione_foto`) |
| GET | `/clienti/segnalazioni` | cliente | Storico delle proprie segnalazioni con foto allegate |
| GET/POST | `/veicoli/{id}/manutenzioni` | operatore, admin | Registrazione manutenzioni |
| GET/POST | `/veicoli/{id}/trasferimenti` | operatore, admin | Programma trasferimenti tra sedi |
| PATCH | `/trasferimenti/{id}/stato` | operatore, admin | Completa/annulla trasferimento (sposta il veicolo) |
| GET/POST | `/prenotazioni/{id}/checkin`, `/checkout`, `/ispezioni` | operatore, admin | Ispezioni di ritiro/riconsegna con foto |
| GET/POST/PATCH | `/dashboard/comunicazioni` (+ assegnazione) | staff | Comunicazioni interne cifrate per sede |
| GET | `/dashboard/operatori`, `/dashboard/sedi`, `/dashboard/fermi`, `/dashboard/clienti` | staff | Supporto alla dashboard |
| POST/PUT/DELETE | `/admin/utenti` | admin | Gestione operatori e utenti |
| GET | `/admin/audit` | admin | Audit accessi ai dati personali |
| POST/GET | `/foto` (+ `/{id}`, `DELETE /{id}`) | autenticato | Upload e consultazione foto sicure |
| POST/GET | `/analytics/kpi/*`, `/analytics/kpi-dai/*` | staff | KPI calcolati e KPI DAI |
| POST/GET | `/analytics/previsioni*`, `/analytics/previsioni-domanda` | staff | Prezzi ML, import DAI, domanda |
| GET | `/analytics/previsioni/miglior-prezzo` | cliente, operatore, admin, CEO | Prezzo previsto per sede, categoria e periodo; `null` se non è disponibile una previsione |
| POST/GET/PATCH | `/analytics/classificazioni*` | staff | Classificazioni ML segnalazioni |

**Implementati dopo il SAL 1 / recenti:**

- [x] Cliente: proroga prenotazioni (`POST /prenotazioni/{id}/proroga` + UI in `/clienti/prenotazioni`, 2026-12-17)
- [x] Refresh token, blocco dopo tentativi di login falliti (423 via Redis), MFA TOTP (2026-12-15)
- [x] Componenti React di upload foto nel wizard segnalazioni (upload `POST /foto` + `foto_ids` in creazione, 2026-12-15)
- [x] Dashboard staff: `tasso_utilizzo` (%) nelle KPI card, sezione Segnalazioni con ricerca `?q=` + validazione ML e sezione Comunicazioni interne (2026-12-17)
- [x] Inferenza live del classificatore segnalazioni DAI (`services/classificatore.py` + `dai/modelli/classificatore_v1.json.gz`, TF-IDF+LogReg + RAG k-NN in Python puro): classifica automaticamente le nuove segnalazioni (`POST /veicoli/{id}/segnalazioni` e danni da check-out) in coda pending senza azioni automatiche sul testo libero (2026-12-18)

L'elenco completo e sempre aggiornato (71 operazioni HTTP) è generato dall'API su `/docs` (OpenAPI 3.1).

## 10. Struttura del repository

```
buby-rent/
├── docker-compose.yml            base production-ready (nessun default per i segreti)
├── docker-compose.dev.yml        sviluppo: Mailpit, pgAdmin, Redis, hot-reload, porta API
├── docker-compose.prod.yml       produzione: repliche, limiti risorse, log, rolling update
├── .env.example                  template senza segreti di default
├── DEMO.md                       guida alla presentazione finale
├── carica_dati_dai.sh            import dati + analytics DAI
├── uploads/                      foto caricate (volume persistente, non versionato)
├── api/
│   ├── Dockerfile                multi-stage: builder → development | production (non-root)
│   ├── Dockerfile.test           immagine test con pytest + Pillow
│   ├── alembic/                  18 migrazioni: 0001 baseline → d8e9f0a1b2c3 FK utenti SET NULL
│   │                             (0002 rimuove Supabase, 0003 analytics, 0004 KPI DAI,
│   │                             0005 foto+audit, 0006..93395 tariffe/schema DAI,
│   │                             c3f8 FTS GIN, d4e5 partizioni, e5f6 foto-segnalazioni,
│   │                             f6a7 verifica email, c7d8 MFA, d8e9 FK SET NULL)
│   └── app/
│       ├── main.py               FastAPI, CORS, log richieste, 13 moduli router (71 operazioni)
│       ├── config.py             variabili d'ambiente (UPLOAD_DIR, RETENTION_HOUR)
│       ├── database.py, models.py (22 tabelle), schemas.py
│       ├── availability.py       sovrapposizioni + impegni pianificati + SELECT … FOR UPDATE
│       ├── security.py           bcrypt + JWT + refresh token Redis;
│       │                         crypto.py, encrypted_types.py, rotate_keys.py
│       ├── deps.py               utente_corrente e richiedi_ruoli (ruolo dal DB)
│       ├── retention.py          CLI retention (logica in services/)
│       ├── import_csv.py, import_dai.py, export_dai.py, seed.py
│       ├── services/             admin, analytics, audit, classificatore, dashboard,
│       │                         ispezioni, manutenzioni, mfa, partizioni, retention,
│       │                         segnalazioni, storage, tariffe, trasferimenti, uploads
│       ├── routers/              13 moduli: auth, veicoli, prenotazioni, dashboard,
│       │                         segnalazioni, manutenzioni, trasferimenti (+stato),
│       │                         ispezioni, admin, analytics, foto, audit
│       └── tests/                100 test API pytest (16 file: API, migrazioni, import DAI, upload/audit/retention/FK GDPR, storage S3, ricerca, partizioni, foto-segnalazioni, disponibilità-impegni, lockout, export DAI, verifica email, MFA, ispezioni-foto, proroga, classificatore live)
└── frontend/
    ├── Dockerfile                multi-stage: builder → development (bun) | production (node non-root)
    └── src/
        ├── routes/               `/` (login staff) · `/dashboard` · `/clienti/*` (5 rotte cliente)
        ├── lib/api.ts            client API tipizzato
        ├── lib/labels.ts         sedi DAI, stati, ruoli, icone
        └── components/ui/        shadcn/ui
```

## 11. Installazione e avvio

Requisiti: Docker e Docker Compose.

```bash
cd buby-rent
cp -n .env.example ../.env
docker compose --env-file ../.env up --build
```

- API: http://localhost:8000 (documentazione interattiva su `/docs`)
- Frontend: http://localhost:3000
- Health check API: http://localhost:8000/health
- pgAdmin (sola lettura, per l'admin): http://localhost:8080

All'avvio le tabelle vengono create e vengono caricate le 5 sedi (Torino Lingotto, Alba, Bardonecchia, Stresa, Casale Monferrato) con un operatore per sede, oltre agli account admin e CEO. Con `SEED_DATI_MOCK=false` non viene creata la flotta demo: i dati si importano dai CSV del team DAI con lo script `./carica_dati_dai.sh` oppure manualmente con `python -m app.import_dai /dai` (procedura in `buby-rent/README.md`).

| Ruolo | Email | Password |
| --- | --- | --- |
| admin | `admin@buby.it` | `admin12345` |
| operatore (sede 1, Torino Lingotto) | `operatore@buby.it` | `operatore12345` |
| operatore Torino Lingotto | `operatore.lingotto@buby.it` | `operatore12345` |
| operatore Alba | `operatore.alba@buby.it` | `operatore12345` |
| operatore Bardonecchia | `operatore.bardonecchia@buby.it` | `operatore12345` |
| operatore Stresa | `operatore.stresa@buby.it` | `operatore12345` |
| operatore Casale Monferrato | `operatore.casale-monferrato@buby.it` | `operatore12345` |
| CEO (tutte le sedi, sola lettura) | `buby@buby.it` | `buby12345` |

Nel file `.env` imposta `POSTGRES_PASSWORD`, `SECRET_KEY`, `ENCRYPTION_KEYS`, `BLIND_INDEX_KEY` (comandi per generarle in `.env.example`) e cambia le password di prova. Non committare mai `.env`. Se `ENCRYPTION_KEYS` e `BLIND_INDEX_KEY` restano vuote l'API usa chiavi di sviluppo e lo segnala nei log. Se aggiorni da una versione precedente, ricrea il database con `docker compose down -v`. Su `/docs` il pulsante Authorize permette di provare gli endpoint protetti dopo il login.

Per fermare i servizi: `docker compose down`. Per cancellare anche il database: `docker compose down -v`.

## 12. Stato attuale e da fare

**Fatto**

- Scheletro del repository con Docker Compose, FastAPI e PostgreSQL
- Modelli `Sede`, `Veicolo`, `Cliente`, `Prenotazione`, `Tariffa` con schema completo allineato al contratto DAI (22 tabelle)
- Ricerca dei veicoli disponibili e creazione di prenotazioni con controllo delle sovrapposizioni
- Ispezioni di ritiro/riconsegna, check-in/check-out, segnalazioni, manutenzioni e trasferimenti
- Dashboard operativa React con conteggi, flotta e filtri per sede
- Comunicazioni interne cifrate, con coda per sede e vista globale per admin e CEO
- Autenticazione JWT con refresh token Redis: registrazione, login, refresh con rotazione, logout con blacklist, ruoli cliente, operatore e admin, permessi per endpoint
- Cambio di stato dei veicoli riservato a operatori e admin
- Cifratura di nome ed email, con impronta HMAC per login e duplicati, e rotazione delle chiavi
- Diritti GDPR di accesso, portabilità, rettifica e cancellazione, e registrazione dell'accettazione dell'informativa
- Dati demo e sedi allineate a quelle del team DAI (Torino Lingotto, Alba, Bardonecchia, Stresa, Casale Monferrato)
- Import completo dei CSV del team DAI (`python -m app.import_dai /dai --analytics` o `./carica_dati_dai.sh --analytics`): 150 veicoli (arricchiti con `flotta_con_tariffe.csv`), 38 tariffe, 11.306 prenotazioni, **1.864 manutenzioni** (storiche e `in_corso`), **3.439 segnalazioni classificate** (categoria, urgenza, sintesi depurata, targa estratta), **3.439 classificazioni ML**, 65 KPI mensili, 60 previsioni domanda (`ridge_v1`) e 60 previsioni prezzo (`ridge_pricing_v1`). Vedi [docs/CONTRATTO-DATI.md](./docs/CONTRATTO-DATI.md), [dai/DIZIONARIO_DATI.md](./dai/DIZIONARIO_DATI.md) e [dai/REPORT_RISULTATI.md](./dai/REPORT_RISULTATI.md)
- Migrazioni database con Alembic (18 revisioni: `0001` → `d8e9f0a1b2c3`, incluse `c3f8` full-text search segnalazioni, `d4e5` partizionamento `access_log` solo PostgreSQL, `e5f6` foto-segnalazioni, `f6a7` verifica email, `c7d8` MFA TOTP e `d8e9` `ON DELETE SET NULL` per `DELETE /auth/me` GDPR, applicate all'avvio da `docker compose up`)
- Architettura backend modulare: services/ + routers/ per separazione logica/HTTP
- Endpoint admin per gestione utenti (crea, aggiorna, elimina operatori)
- Rimozione completa Supabase Auth (solo JWT proprietario)
- **Modulo Analytics e inferenza live**: KPI per sede/periodo, previsioni prezzo ML, classificazioni automatiche segnalazioni sia in import batch (`import_dai.py`) sia **live** su ogni nuova segnalazione e danno da check-out (`services/classificatore.py` con artefatto portabile `dai/modelli/classificatore_v1.json.gz`, zero dipendenze ML nell'API, solo coda di validazione operatore)
- Endpoint analytics: 16 route per KPI, KPI DAI, previsioni (domanda e prezzo) e classificazioni con import DAI (`--analytics`)
- **Frontend area Clienti**: 5 rotte (`/clienti/login`, `/clienti/veicoli`, `/clienti/prenotazione`, `/clienti/prenotazioni`, `/clienti/segnalazioni`) con login/registrazione, ricerca per sede/date/categoria, prezzi dal listino DAI 2025–2027 (con override dinamico da `previsioni_prezzo.csv` sulla finestra previsiva ML), annullamento e **proroga noleggio**, immagini veicolo a cascata (foto modello in `frontend/src/assets/foto-modelli/` → foto tipologia `/foto-tipologie/<slug>.webp` popolata di default in `import_csv.py` e `GET /veicoli/disponibili` → `placeholder.svg`), wizard segnalazioni con foto
- **Check-in/check-out operativo con ispezioni** (backlog §9.5): la dashboard per operatore/admin espone le prenotazioni della sede in attesa di ritiro o riconsegna; il modale raccoglie km, carburante/batteria, foto (upload `POST /foto`, persistita come `foto_id`), note e danni. Fix collegato: prima il contratto accettava `foto_url` ma il servizio la scartava, ora le ispezioni conservano `foto_id` con validazione di proprietà/sede
- **Dashboard operatore/admin/CEO con KPI DAI**: tabelle `kpi_sede_mese` e `previsioni_domanda` (migrazione 0004) popolate dagli export DAI (`--analytics`); grafico domanda prevista con serie per sede e sezione KPI economici (ricavi, utilizzo, giorni fermo, valutazione media: propria sede per operatore via `GET /analytics/kpi-dai/sede/{id}`, tutte le sedi per admin e CEO)
- **Upload foto sicuro** (migrazione 0005): `POST/GET/DELETE /foto` con validazione MIME e 5 MB, nome random, autorizzazione per sede/proprietà, download sempre via API autenticata. **Modalità confermata per la demo locale containerizzata: filesystem locale** (`UPLOAD_DIR=/code/uploads` montato su `./uploads` sia in `api` sia in `worker` per la retention GDPR, `S3_ENDPOINT=` vuoto). Il backend S3-compatible (`services/storage.py`) e la migrazione one-off `python -m app.migra_foto_s3` restano pronti per un'eventuale evoluzione futura verso Cloudflare R2 o S3 self-hosted
- **Audit accessi ai dati personali** (`AccessLog`): traccia export/rettifica/cancellazione GDPR, lettura clienti, upload/lettura foto; consultabile con `GET /admin/audit`; mai dati personali nei log
- **Retention GDPR** (limitazione conservazione): job giornaliero nel worker (email inviate 90gg, clienti inattivi 2 anni anonimizzati, foto orfane 3 anni, audit 5 anni); CLI `python -m app.retention`
- **Pooling e replica di lettura** (Sprint 1 roadmap scalabilità): profile compose `scale` con PgBouncer (transaction pooling) e read replica PostgreSQL; dashboard e analytics leggono via `get_db_read` (`DATABASE_READ_URL`), scritture e `SELECT ... FOR UPDATE` restano sul primario; migrazioni via `DATABASE_URL_DIRECT`. Verificato su PG reale: streaming replication, insert via PgBouncer visibile sulla replica, `FOR UPDATE` attraverso il pool
- **Partizionamento `access_log`** (Sprint 2): range mensile su `creato_il` (solo PostgreSQL, migrazione `d4e5`) con partizione `access_log_default` di sicurezza; il worker crea le partizioni future una volta al giorno (`services/partizioni.py`); su SQLite la migrazione è un no-op
- **Disponibilità con impegni pianificati** (backlog §9.2, 2026-12-15): `availability.ha_impegni_pianificati` esclude dai `GET /veicoli/disponibili` e dal `POST /prenotazioni` (409) i periodi che si sovrappongono a manutenzioni `programmata/in_corso` o trasferimenti `programmato/in_corso`; finestre a scadenza aperta (`fine` NULL) bloccano dall'inizio in poi. Valido anche per veicoli importati dal DAI o rientrati in servizio con intervento futuro ancora aperto
- **Blocco login dopo tentativi falliti** (backlog §9.7, 2026-12-15): 5 errori consecutivi → HTTP 423 per 15 minuti; contatore in Redis (`buby:login_fail:<blind_index>`, TTL 15 min, nessuna email in chiaro), azzerato all'accesso riuscito

**Da fare**

- [x] Conservazione dei dati: periodi di retention e cancellazione automatica (job worker + CLI)
- [x] Log degli accessi ai dati personali (AccessLog + GET /admin/audit)
- [ ] Cifratura dei futuri campi personali (telefono, patente, testo delle segnalazioni)
- [x] Pseudonimizzazione dei dati consegnati al team DAI (`python -m app.export_dai` + scrubber PII nel notebook `05`)
- [ ] Registro dei trattamenti, informativa e procedura per le violazioni (con il cliente, organizzativo)
- [x] Refresh token con rotazione e logout lato server (Redis)
- [x] Blocco dopo tentativi di login falliti (HTTP 423 via Redis), MFA TOTP + recovery code
- [x] Verifica temporale di manutenzioni e trasferimenti nella disponibilità (`availability.ha_impegni_pianificati`)
- [x] Upload e conservazione sicura delle foto (`POST /foto`, validazione MIME/5MB, path traversal protetto; confermato filesystem locale `./uploads:/code/uploads` per la demo)
- [x] Gestione utenti da parte dell'admin (creare operatori, cambiare ruoli)
- [x] Import completo dei dati del team DAI (veicoli, tariffe, prenotazioni, manutenzioni, segnalazioni classificate, classificazioni ML, KPI e previsioni domanda/prezzo); contratto dati in [docs/CONTRATTO-DATI.md](./docs/CONTRATTO-DATI.md), dizionario dati in [dai/DIZIONARIO_DATI.md](./dai/DIZIONARIO_DATI.md) e report dei risultati in [dai/REPORT_RISULTATI.md](./dai/REPORT_RISULTATI.md)
- [x] Migrazioni con Alembic (18 revisioni `0001` → `d8e9f0a1b2c3`, 22 tabelle, applicate all'avvio da `docker compose up`)
- [x] Test automatici e verifiche live: 100 test API pytest + 28 test Vitest + stack containerizzato Podman live verificato con PostgreSQL 16 reale (`SELECT ... FOR UPDATE`, GIN FTS `?q=`, partizioni `access_log`, GDPR `DELETE /auth/me` con audit `utente_id=NULL`), foto locali condivise tra `api` e `worker`, `./carica_dati_dai.sh --analytics` (0 scarti) e consegna email reale `worker` → Mailpit
- [ ] Prove Playwright `@demo`/`@stack`, rotazione credenziali in `.env` (rimozione `.env` dal tracking git) e futuro deploy cloud HTTPS + monitoraggio
- [x] Area cliente nel frontend React (login, ricerca, prenotazione, proroga, annullamento, storico, segnalazioni)
- [x] Area operatore/CEO nel frontend React (flotta, check-in/check-out, manutenzioni, trasferimenti, segnalazioni `?q=` + validazione ML, comunicazioni interne, KPI utilizzo/ricavi/fermi e previsioni domanda)

## 13. Piano di lavoro

1. **Settimane 1-2**: requisiti, architettura, bozza di schema e contratto API, mock dei dati.
2. **Fino al 20 novembre**: backend base (auth, sedi, veicoli, prenotazioni), interfaccia cliente con dati mock, preparazione del SAL 1.
3. **Dopo il SAL 1**: area operatore, check-in e check-out, manutenzioni, trasferimenti, dashboard.
4. **Settimane finali**: import dei dati reali, integrazione di previsioni e classificazione, test, correzioni.
5. **Entro il 22 gennaio 2027**: documentazione, prove pre-demo in locale containerizzato, slide e demo finale davanti all'azienda.

## 14. Consegne e valutazione

**Consegne WSA**

- Applicazione funzionante con database, API e interfaccia
- Documentazione tecnica (architettura e API)
- Repository del codice con istruzioni di installazione
- Demo finale davanti all'azienda

**Criteri**: qualità dell'architettura e del codice, funzionamento e usabilità dell'applicazione, integrazione con i dati reali, collaborazione tra i team, rispetto delle scadenze, chiarezza della documentazione, efficacia della demo.

## 15. Rischi e attenzioni

- **Contratto dati cambiato dopo il congelamento**: concordare lo schema per tempo e versionarlo.
- **Dati reali diversi dai mock**: validare i campi in ingresso e prevedere valori mancanti.
- **Doppie prenotazioni**: gestire la concorrenza con transazioni (già fatto per le prenotazioni).
- **Dati personali di clienti ed email**: rispetto di GDPR, anonimizzazione e NDA, come richiesto dal cliente. Misure e checklist alla sezione 8.
- **Perdita delle chiavi di cifratura**: i dati diventano illeggibili. Fare un backup delle chiavi separato da quello del database.
- **Testo libero con dati personali** (segnalazioni, email): non va dato al team DAI senza averlo prima ripulito.
- **Foto delle ispezioni e segnalazioni**: confermato **filesystem locale** (`./uploads:/code/uploads` condiviso tra `api` e `worker`, limite 5 MB, MIME validati, accesso solo via `GET /foto/{id}` autenticato) per la demo locale containerizzata; client S3-compatible (`services/storage.py`) pronto per eventuale passaggio futuro a Cloudflare R2.
- **Segreti**: le credenziali e la `SECRET_KEY` stanno solo in `.env`, mai nel repository. Con la chiave di sviluppo i token sono falsificabili: in consegna usa sempre una chiave vera.
- **Password di prova**: `admin12345` e `operatore12345` sono solo per lo sviluppo e vanno cambiate prima della demo.
- **HTTPS**: i token viaggiano in chiaro su HTTP. Per un uso reale serve HTTPS (reverse proxy).
