# Roadmap Scalabilità – Buby Rent

Valutazione architetturale e roadmap di miglioramento. Stato: **PostgreSQL + Redis + filesystem** coprono il dominio attuale; il focus è ottimizzare prima di introdurre nuove tecnologie.

> Aggiornata: 2026-12-15 · Presentazione finale: 22 gennaio 2027

---

## 1. Stato attuale

| Componente | Tecnologia | Uso |
|------------|------------|-----|
| Primario | PostgreSQL 16 | Dominio relazionale (21 tabelle) |
| Cache/sessioni | Redis | JWT refresh token, blacklist |
| File storage | Filesystem locale | Foto ispezioni |
| Coda email | Tabella `email_da_inviare` + worker | Polling DB |

## 2. Serve un NoSQL? Verdetto: **no, non oggi**

PostgreSQL copre nativamente i pattern per cui di solito si introduce NoSQL:

| Bisogno "NoSQL" | Soluzione già in PostgreSQL |
|-----------------|------------------------------|
| JSON flessibile | `JSONB` (`features_input`, `extra_servizi_eur`) |
| Full-text search | `tsvector` + `tsquery` + `pg_trgm` |
| Documenti semi-strutturati | `JSONB` + indice GIN |
| Geospaziale | Colonne `latitudine`/`longitudine` + PostGIS ready |
| Time-series | Partitioning nativo (+ TimescaleDB se serve) |
| Caching/sessioni | Redis (già presente) |

### Quando riconsiderare un NoSQL

| Scenario | Tecnologia candidata | Priorità |
|----------|---------------------|----------|
| Log ad alto volume (> 10M righe/mese: `access_log`, audit) | ClickHouse / Elasticsearch / Loki | Media |
| Full-text search avanzato su testi liberi | Elasticsearch / Meilisearch / Typesense | Bassa (pg_trgm sufficiente) |
| Telemetria/GPS veicoli ad alta frequenza | TimescaleDB / InfluxDB / QuestDB | **Alta solo se arrivano GPS** |
| Analytics OLAP su storico | ClickHouse / DuckDB | Media |
| Geospaziale complesso (routing, isocrone) | PostGIS / Redis Geo | Bassa |

**Regola**: si introduce un NoSQL solo quando PostgreSQL diventa il collo di bottiglia misurato, non in anticipo.

---

## 3. Miglioramenti senza NoSQL (alta ROI)

| Area | Intervento | Impatto | Sforzo |
|------|------------|---------|--------|
| Connection pooling | PgBouncer (transaction pooling) davanti a PG | 🔴 Critico: risolve esaurimento connessioni | 🟢 Basso |
| Read replicas | 1–2 replica PG in sola lettura per dashboard/analytics | 🔴 Critico: scarica il master | 🟡 Medio |
| Partitioning | `prenotazioni`, `access_log` a range mensile | 🟠 Alto: query storiche veloci, retention semplificata | 🟡 Medio |
| Materialized views | KPI dashboard, refresh incrementale di `analytics.kpi_sede_mese` | 🟠 Alto: dashboard < 100 ms | 🟡 Medio |
| Archiving | `pg_partman` + `pg_cron` per `access_log`, `email_da_inviare` | 🟡 Medio | 🟢 Basso |
| Full-text search PG | `to_tsvector('italian', testo)` + indice GIN su `segnalazioni.testo` | 🟢 Facile | 🟢 Basso |
| JSONB + GIN | Estendere a `note_operatore`, testi liberi | 🟢 Facile | 🟢 Basso |

---

## 4. File storage: decisione presa — MinIO per la demo

> **Blocco externo (2026-12-15)**: le immagini pubbliche `minio/minio`,
> `bitnami/minio` e `ghcr.io/minio/minio` non sono più distribuite (pull negato).
> Il codice storage è già S3-generico (`services/storage.py`, bucket creato al
> primo uso): per la demo servono un mirror privato dell'immagine o un'alternativa
> S3-compatible (variabile `S3_IMAGE` nel compose, es. SeaweedFS con gateway S3).
> Scelta temporanea accettabile: filesystem in demo, R2 in produzione. Decisione
> da confermare con il team prima del 22 gennaio.

> **Decisione (2026-12-13)**: **MinIO self-hosted per la demo**, **Cloudflare R2 proposto al cliente** per la produzione.

| Ambiente | Soluzione | Motivazione |
|----------|-----------|-------------|
| **Demo (22 gennaio 2027)** | **MinIO self-hosted** nel docker-compose | Nessuna dipendenza esterna, S3-compatible, costi zero, controllo totale, demo riproducibile offline |
| **Produzione (proposta cliente)** | **Cloudflare R2** | Gratis fino a 10 GB/mese, **zero egress fees**, CDN globale integrato, versioning e lifecycle policy incluse |

### Cambi tecnici richiesti (identici per entrambi)

- Campo `Foto.url` → puntatore a `s3://bucket/chiave` + signed URL; l'endpoint `/foto/{id}` resta e aggiunge il redirect
- Configurazione via variabili: `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` (MinIO) / `R2_ACCOUNT_ID`, `R2_ACCESS_KEY`, `R2_SECRET_KEY` (R2)
- Il client S3 (boto3/minio-py) è lo stesso: cambia solo l'endpoint → portabilità demo → produzione senza refactoring
- Migrazione file esistenti: script one-off che carica `uploads/` nel bucket e aggiorna `Foto.url`

---

## 5. Roadmap per sprint

> Stato 2026-12-15: **Sprint 1, 2, 3 e 4 completati** e verificati su PostgreSQL reale.
> Sprint 1: PgBouncer (profile `scale`, transaction pooling, auth scram) + read replica;
> letture dashboard/analytics via `get_db_read`, scritture e `FOR UPDATE` sul primario.
> Sprint 2: `access_log` partizionata per mese (migrazione `d4e5`, solo PG) + job worker
> per le partizioni future. **Materialized view rinviata** secondo i criteri di trigger §6:
> nessuna query misurata oltre soglia (con 11k prenotazioni le aggregate live restano < 100 ms);
> si riprende se in produzione si supera il trigger "dashboard > 500 ms ripetuto".
> Sprint 3: MinIO + signed URL (profile `s3`). Sprint 4: full-text `?q=` segnalazioni.
> Sprint 5 (TimescaleDB) resta condizionale all'arrivo di GPS/telemetria.

| Sprint | Focus | Deliverable |
|--------|-------|-------------|
| 1 | PgBouncer + read replica | Zero connection exhaustion; analytics scaricate dal master |
| 2 | Partitioning `prenotazioni`/`access_log` + materialized view KPI | Dashboard < 50 ms; storico < 1 s |
| 3 | **MinIO in docker-compose** per foto + signed URL | Foto scalabili in demo; R2 proposto al cliente per produzione (zero egress fees, CDN) |
| 4 | Full-text search PostgreSQL (segnalazioni, note) | Ricerca istantanea senza Elasticsearch |
| 5 | TimescaleDB | Solo se arrivano GPS/telemetria; altrimenti rinvia |

---

## 6. Criteri di trigger (quando agire)

| Indicatore | Soglia | Azione |
|-----------|--------|--------|
| Connessioni PG attive | > 80% di `max_connections` | PgBouncer |
| Query dashboard > 500 ms | Ripetuto in produzione | Materialized view + read replica |
| `access_log` > 10M righe o > 5 GB | Misurato | Partitioning + archiving |
| Foto totali > 10 GB o > 50k file | Misurato | Già previsto: MinIO in demo, R2 in produzione (proposta cliente) |
| Telemetria/GPS in roadmap prodotto | Decisione cliente | TimescaleDB |
| Ricerca testi con `ILIKE '%…%'` > 1 s | Misurato | Indice GIN + pg_trgm, poi valutare Meilisearch |

---

## 7. Cosa NON fare

- Non introdurre MongoDB/DocumentDB: il dominio è relazionale e JSONB copre i casi flessibili.
- Non introdurre Elasticsearch prima di misurare che `pg_trgm` non basti.
- Non aggiungere kafka/RabbitMQ: la coda email su tabella + worker è sufficiente a questo volume.
- Non gestire segreti o chiavi in variabili di compose senza un gestore segreti in produzione.
