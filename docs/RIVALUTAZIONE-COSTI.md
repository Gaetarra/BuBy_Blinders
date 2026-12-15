# Rivalutazione costi – Buby Rent

> Versione: 1.0 · Data: 15 dicembre 2026 · Stato: `main` (commit `35d095e`)
> Premessa: stima di mercato indiretta per trattative (freelance/senior studio e agenzia italiana),
> non perizia formale. Le cifre dipendono da chi firma, SLA e garanzie.

---

## 1. Cosa vale il progetto oggi

| Dimensione | Contenuto |
|---|---|
| API | 44 endpoint, 21 tabelle, 15 migrazioni Alembic, cifratura applicativa Fernet + blind index |
| Sicurezza | JWT + refresh token Redis + blacklist, MFA TOTP con recovery monouso, lockout login (5 tentativi → 423/15 min), audit nominativo, retention GDPR, verifica email alla registrazione |
| Frontend | area cliente completa (login/registrazione, veicoli, prenotazione, storico con annullamento, wizard segnalazioni con foto); dashboard operatore/admin/CEO con operatività check-in/check-out, gestione utenti, sicurezza account MFA |
| Scalabilità | storage foto S3-compatibile (MinIO demo / Cloudflare R2 produzione), full-text PostgreSQL, PgBouncer + read replica, partizionamento mensile `access_log` — verificati su PostgreSQL reale |
| Qualità | 85 test backend + 19 frontend + E2E Playwright (smoke `@demo` in CI), CI/CD GitHub Actions, documentazione allineata |

Riferimenti tecnici: `docs/ROADMAP-SCALABILITA.md`, `AGENTS.md`, `DOCUMENTAZIONE.md`.

## 2. Valore di realizzazione (range freelance/studio senior)

| Componente | Stima |
|---|---|
| Baseline pre-roadmap (valutazione interna del 14 dicembre) | €50k – 90k |
| Roadmap scalabilità sprint 1–4 (storage S3, full-text, pooling+replica, partizionamento) | +€8k – 16k |
| Backlog chiuso (gestione utenti, foto nel wizard, pseudonimizzazione DAI, verifica email, MFA+lockout, operatività check-in/check-out, E2E) | +€19k – 30k |
| **Totale rivalutato** | **€75k – 125k** (equivalente freelance) · **agenzia €150k – 230k** |

Cross-check per sforzo: ~280–395 giornate/uomo totali × €250–400/giorno = €70k–158k, coerente col range.

## 3. Esercizio: manutenzione e SLA

Superficie operativa aumentata (replica, partizioni, object storage, MFA, E2E): **18–22% del valore di sviluppo all'anno**.

| Modello | annuo | mensile |
|---|---|---|
| Freelance/senior (SLA leggero) | €16k – 22k | €1.000 – 1.500 |
| Agenzia (SLA 99,5% + reperibilità) | €28k – 40k | €2.000 – 2.800 |

Fuori SLA: €50–80/h freelance, €90–130/h agenzia. Include patch dipendenze, verifica backup/retention,
monitoraggio delle soglie della roadmap (connessioni PG, replica lag, dimensione `access_log`,
foto > 10 GB), supporto utenti.

## 4. Budget evoluzioni (resto backlog + futuro)

| Lavoro | Stima |
|---|---|
| Deploy cloud + reverse proxy HTTPS + monitoraggio (§9.8) | €4k – 8k |
| Provider SMTP in produzione al posto di Mailpit (§9.6): configurazione + DPA, free tier | €0 – 0.5k |
| Lettore IMAP in entrata (solo se requisito di prodotto; fuori scope attuale) | €2k – 4k, **non** incluso nell'involucro |
| Test concorrenza PostgreSQL reale + worker/Mailpit + CI spec `@stack` (§9.4) | €3k – 5k |
| TimescaleDB (solo se arrivano GPS/telemetria) | €3k – 6k |
| **Involucro evolutivo consigliato** | **€7k – 14k** oppure retainer €1.500–2.500/mese |

> Mailpit resta lo strumento di dev/demo (offline, riproducibile, UI su `:8025`); la consegna in
> produzione passa da un provider SMTP con SPF/DKIM/DMARC e DPA: stesso codice, solo configurazione
> (`SMTP_*`/`MAIL_FROM`). La variante IMAP in entrata entra nell'involucro solo se il cliente la
> rende requisito di prodotto.

## 5. Infrastruttura (costi terzi, annui)

| Voce | Costo |
|---|---|
| VPS con replica PostgreSQL + PgBouncer + MinIO | €700 – 1.800 |
| Cloudflare R2 (storage foto produzione) | ~€0 sotto i 10 GB/mese, zero egress |
| Monitoraggio (Prometheus/Grafana gestiti) | opzionale +€300 |

## 6. Leve di trattativa

**Alzano il range**

- 104 test automatizzati con CI ed E2E browser
- GDPR con cifratura applicativa, MFA, audit nominativo e retention verificati
- Scalabilità implementata *e misurata* (verifiche su PostgreSQL reale, non slide)
- Documentazione completa e allineata (AGENTS, DOCUMENTAZIONE, README, roadmap)
- Bug reali trovati e chiusi in sviluppo: foto delle ispezioni scartate dal servizio,
  foto dell'operatore invisibili al proprio elenco

**Abbassano il range**

- Contesto ITS/demo: nessun traffico reale né SLA subiti in produzione
- Team composto, non struttura strutturata
- Deploy cloud non realizzato (§9.8)
- Immagine MinIO non più distribuita pubblicamente: mirror o alternativa da definire
- MFA senza flow di reset completo (solo recovery code monouso)

## 7. Offerte consigliate

1. **Chiavi in mano**: €75k – 95k con consegna documentata e 3 mesi di garanzia.
2. **Misto (consigliato)**: sviluppo a consegna + manutenzione €1.200/mese + involucro
   evoluzioni €1.500/mese svincolabile.
3. **SaaS multi-tenant** (se il cliente vuole rivendere il servizio): richiede +20–30 gg di
   multi-tenancy e fatturazione → canone €300–600/mese per cliente; non incluso nelle cifre sopra.

## 8. Limiti della stima

- Non verificati: traffico/carichi reali, replica sotto carico, provider email reali,
  deploy in cloud, MinIO end-to-end (immagine non distribuita).
- I range assumono chiavi e segretezza gestite dal fornitore; il repo non contiene segreti.
- Prezzi di mercato italiano 2026; un acquirente con requisiti di certificazione (ISO 27001,
  SOC 2) pagherebbe un premio che qui non è quantificato.