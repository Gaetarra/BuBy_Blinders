# Dizionario dei dati – Buby Rent (Caso 3)

Documento di riferimento per tutti i dataset prodotti dal team **DAI** e scambiati con l'applicazione **WSA** (`buby-rent/`). Per il formato degli endpoint REST, gli esempi di risposta JSON e il flusso operativo di import/export vedi [docs/CONTRATTO-DATI.md](../docs/CONTRATTO-DATI.md); per l'analisi completa dei risultati KPI, ML e NLP vedi [REPORT_RISULTATI.md](./REPORT_RISULTATI.md).

---

## 1. Perimetro e convenzioni generali

- **Natura dei dati:** dati **sintetici** (nessuna persona o azienda reale; domini email `example.*`), trattati con le stesse cautele di dati reali (cifratura applicativa Fernet + blind index nel DB WSA, rimozione PII prima di modelli/LLM, export inverso pseudonimizzato).
- **Periodo storico:** `2025-11-01` → `2026-11-10` (375 giorni; 53 settimane complete `2025-11-03` → `2026-11-08`).
- **Orizzonte previsivo:** 4 settimane (`2026-11-09` → `2026-12-06`).
- **Codifica e separatore:** CSV UTF-8, separatore `,` (virgola), decimali con `.` (punto).
- **Date e orari:** ISO 8601 (`YYYY-MM-DD`, `YYYY-MM-DD HH:MM` o `YYYY-MM-DDTHH:MM:SS`), senza fuso orario, convenzione UTC lato API.
- **Identificativo veicolo nell'app:** `targa` per auto e furgoni (`GL305PT`); per le e-bike (prive di targa) si usa `codice_asset` (`EB-TOR-001`).
- **Sedi operative (5):**

| `id_sede` | `nome_sede` (DAI) | `sede` (app WSA) | Comune (Prov.) | Territorio | Veicoli |
| --- | --- | --- | --- | --- | ---: |
| `TOR` | Buby Rent Torino Lingotto | `Torino Lingotto` | Torino (TO) | Pianura / urbano | 52 |
| `ALB` | Buby Rent Alba | `Alba` | Alba (CN) | Collina (Langhe) | 26 |
| `BAR` | Buby Rent Bardonecchia | `Bardonecchia` | Bardonecchia (TO) | Montagna (Alta Val di Susa) | 24 |
| `STR` | Buby Rent Stresa | `Stresa` | Stresa (VB) | Lago Maggiore | 26 |
| `CAS` | Buby Rent Casale Monferrato | `Casale Monferrato` | Casale Monferrato (AL) | Fiume (Po) / pianura | 22 |

### Mappa completa dei dataset

| Area | File | Produttore | Righe | Colonne | Chiave logica | Tabella DB WSA |
| --- | --- | --- | ---: | ---: | --- | --- |
| Anagrafiche | `dai/files/sedi.csv` | Input caso | 5 | 10 | `id_sede` | `sedi` |
| Anagrafiche | `dai/files/flotta.csv` | Input caso | 150 | 14 | `id_veicolo` | `veicoli` |
| Anagrafiche | `dai/files/flotta_con_tariffe.csv` | Input caso | 150 | 21 | `id_veicolo` | `veicoli` (arricchimento) |
| Anagrafiche | `dai/files/tariffe.csv` | Input caso | 38 | 30 | `(codice_tariffa, tipo_veicolo, categoria_tariffaria, sede, valido_dal, valido_al)` | `tariffe` |
| Puliti | `dai/dati_puliti/noleggi_tutti_pulito.csv` | Notebook `01` | 11.402 | 41 | `id_noleggio` | — (input a `04`, `06`, `07`) |
| Puliti | `dai/dati_puliti/manutenzioni_tutti_pulito.csv` | Notebook `02` | 1.865 | 13 | `id_intervento` | — (input a `04`, `07`) |
| Puliti | `dai/dati_puliti/comunicazioni_tutti_pulito.csv` | Notebook `03` | 5.033 | 8 | `id_comunicazione` | — (input a `04`, `05`) |
| Export app | `dai/export_app/veicoli.csv` | Notebook `04` | 150 | 6 | `targa` | `veicoli` |
| Export app | `dai/export_app/tariffe.csv` | Copia listino | 38 | 30 | Chiave composta tariffa | `tariffe` |
| Export app | `dai/export_app/prenotazioni.csv` | Notebook `04` | 11.306 | 7 | `codice_esterno` | `prenotazioni` (+ `clienti`) |
| Export app | `dai/export_app/manutenzioni.csv` | Notebook `04` | 1.864 | 13 | `codice_esterno` | `manutenzioni` |
| Export app | `dai/export_app/segnalazioni.csv` | Notebook `04` + `05` | 3.439 | 12 | `codice_esterno` | `segnalazioni` |
| Export app | `dai/export_app/classificazioni_segnalazioni.csv` | Notebook `05` | 3.439 | 8 | `codice_esterno` | `classificazioni_segnalazione` |
| Export app | `dai/export_app/previsioni_prezzo.csv` | Notebook `06` | 60 | 14 | `(sede, veicolo_tipo, data_inizio, data_fine, modello)` | `previsioni_prezzo` |
| KPI | `dai/kpi/kpi_sede_mese.csv` | Notebook `07` | 65 | 18 | `(id_sede, mese)` | `kpi_sede_mese` |
| KPI | `dai/kpi/kpi_riepilogo_sedi.csv` | Notebook `07` | 6 | 18 | `id_sede` (incl. `TOTALE`) | — (report/analisi) |
| KPI | `dai/kpi/kpi_manutenzioni_tipo.csv` | Notebook `07` | 55 | 9 | `(id_sede, tipo_intervento)` | — (report/analisi) |
| Modelli | `dai/modelli/previsioni.csv` | Notebook `06` | 60 | 5 | `(sede, tipo_veicolo, settimana_inizio)` | `previsioni_domanda` |
| Modelli | `dai/modelli/predizioni_domanda_test.csv` | Notebook `06` | 120 | 9 | `(id_sede, tipo_veicolo, settimana_inizio)` | — (valutazione) |
| Modelli | `dai/modelli/predizioni_baseline_test.csv` | Notebook `05` | 1.007 | 13 | `id_comunicazione` | — (valutazione) |
| Modelli | `dai/modelli/split_comunicazioni.csv` | Notebook `05` | 5.033 | 2 | `id_comunicazione` | — (riproducibilità) |
| Modelli | `dai/modelli/campione_verifica_umana.csv` | Notebook `05` | 50 | 18 | `id_comunicazione` | — (verifica umana cieca) |
| Export WSA → DAI | `prenotazioni_pseudonimizzate.csv` | `app.export_dai` | variabile | 10 | `prenotazione_id` | Da `prenotazioni` |
| Export WSA → DAI | `segnalazioni_pseudonimizzate.csv` | `app.export_dai` | variabile | 6 | `segnalazione_id` | Da `segnalazioni` |

> **Nota su `dai/dati/buby_rent_dati_sporchi/_ground_truth/`:** contiene le etichette reali (`ground_truth_comunicazioni_*.csv`) e il log dei 58.463 difetti iniettati (`log_difetti_strutturati_*.csv`). È riservato **esclusivamente** alla valutazione di pulizia e modelli; non viene mai usato in fase di pulizia o come feature.

---

## 2. Anagrafiche (`dai/files/`)

### 2.1 `sedi.csv` (5 righe, 10 colonne)

| Colonna | Tipo | Nulli | Descrizione / Dominio | Esempio |
| --- | --- | ---: | --- | --- |
| `id_sede` | string(3) PK | 0 | Codice univoco sede (`ALB`, `BAR`, `CAS`, `STR`, `TOR`) | `TOR` |
| `nome_sede` | string | 0 | Denominazione commerciale completa | `Buby Rent Torino Lingotto` |
| `comune` | string | 0 | Comune della sede | `Torino` |
| `provincia` | string(2) | 0 | Sigla provincia (`TO`, `CN`, `AL`, `VB`) | `TO` |
| `cap` | string(5) | 0 | Codice avviamento postale | `10126` |
| `territorio` | string | 0 | Contesto geografico/turistico | `Pianura / urbano` |
| `altitudine_slm_m` | int | 0 | Altitudine sul livello del mare (metri) | `239` |
| `indirizzo` | string | 0 | Indirizzo fittizio della sede | `Via Esempio 15 (fittizio)` |
| `latitudine` | decimal(9,6) | 0 | Latitudine WGS84 | `45.03` |
| `longitudine` | decimal(9,6) | 0 | Longitudine WGS84 | `7.665` |

### 2.2 `flotta.csv` (150 righe, 14 colonne) e `flotta_con_tariffe.csv` (150 righe, 21 colonne)

| Colonna | Tipo | Nulli | Descrizione / Dominio | Esempio |
| --- | --- | ---: | --- | --- |
| `id_veicolo` | string PK | 0 | Codice interno del veicolo (`<SEDE>-<NN>`) | `TOR-01` |
| `tipo_mezzo` | enum | 0 | `auto`, `furgone`, `e-bike` (mappato in `ebike` nell'app) | `auto` |
| `tipologia` | string | 0 | Sottocategoria veicolo (13 valori: Utilitaria, SUV, E-bike MTB, Furgone medio, ecc.) | `Utilitaria` |
| `marca` | string | 0 | Casa produttrice (21 marche) | `Fiat` |
| `modello` | string | 0 | Modello commerciale (56 varianti) | `Panda 1.0 Hybrid` |
| `alimentazione` | enum | 0 | `Benzina`, `Diesel`, `GPL`, `Ibrido`, `Ibrido plug-in`, `Elettrico`, `Elettrico (pedalata assistita)` | `Ibrido` |
| `targa` | string(20) | 38 | Targa stradale (presente per 112 auto/furgoni; nulla per 38 e-bike) | `GL305PT` |
| `codice_asset` | string(20) | 112 | Codice cespite per e-bike (`EB-<SEDE>-<NNN>`; nullo per auto/furgoni) | `EB-TOR-001` |
| `anno_immatricolazione` | int | 0 | Anno di immatricolazione (`2022`–`2025`) | `2023` |
| `km_iniziali` | int | 0 | Chilometraggio all'inizio del periodo storico | `76900` |
| `posti` | int | 0 | Numero di posti (`1`, `3`, `4`, `5`, `7`) | `5` |
| `id_sede` | string FK | 0 | Riferimento a `sedi.id_sede` | `TOR` |
| `codice_tariffa` | string(5) FK | 0 | Codice fascia tariffaria (`tariffe.codice_tariffa`, 15 codici) | `UTI` |
| `stato` | enum | 0 | Stato iniziale anagrafica (`disponibile`) | `disponibile` |

Colonne aggiuntive denormalizzate presenti solo in `flotta_con_tariffe.csv` (da listino 2025–2026): `tariffa_giorno_eur`, `tariffa_weekend_2gg_eur`, `tariffa_settimana_eur`, `tariffa_mezza_giornata_eur` (solo 38 e-bike), `km_inclusi_giorno` (nullo per 38 e-bike), `costo_extra_km_eur`, `cauzione_eur`.

### 2.3 `tariffe.csv` (`dai/files/tariffe.csv` e `dai/export_app/tariffe.csv`, 38 righe, 30 colonne)

Listino versionato: 15 tariffe storiche (`valido_dal = 2025-11-01`, `valido_al = 2026-11-30`, `attiva = false`) + 23 tariffe correnti (`valido_dal = 2026-12-01`, `valido_al = 2027-12-31`, `attiva = true`, di cui 8 specifiche per sede `Alba`, `Bardonecchia`, `Stresa`).

| Colonna | Tipo | Nulli | Descrizione / Dominio | Esempio |
| --- | --- | ---: | --- | --- |
| `codice_tariffa` | string(5) | 0 | Codice tariffa (15 codici: `UTI`, `CAB`, `SUV`, `BTR`, `BMT`, ecc.) | `UTI` |
| `tipo_veicolo` | enum | 0 | `auto`, `furgone`, `ebike` | `auto` |
| `categoria_tariffaria` | string(60) | 0 | Descrizione fascia (15 categorie) | `Utilitaria` |
| `sede` | string(100) | 30 | Vuoto = valida per tutte le sedi; valorizzato = override sede (`Alba`, `Bardonecchia`, `Stresa`) | `Bardonecchia` |
| `tariffa_mezza_giornata_eur` | decimal(8,2) | 27 | Tariffa mezza giornata (e-bike e alcune fasce 2027) | `15.00` |
| `tariffa_giorno_eur` | decimal(8,2) | 0 | Tariffa giornaliera base IVA inclusa (€) | `35.00` |
| `tariffa_weekend_2gg_eur` | decimal(8,2) | 0 | Tariffa weekend 2 giorni (€) | `60.00` |
| `tariffa_settimana_eur` | decimal(8,2) | 0 | Tariffa settimanale (€) | `210.00` |
| `coeff_bassa_stagione` | decimal(4,2) | 0 | Moltiplicatore bassa stagione (`0.80` o `0.85`) | `0.85` |
| `coeff_alta_stagione` | decimal(4,2) | 0 | Moltiplicatore alta stagione (`1.25`–`1.45`) | `1.25` |
| `mesi_alta_stagione` | string | 0 | Mesi `MM` separati da `|` | `06|07|08|09` |
| `mesi_bassa_stagione` | string | 0 | Mesi `MM` separati da `|` | `01|02|11|12` |
| `km_inclusi_giorno` | int | 8 | Km inclusi/giorno (`150`–`300`; nullo per e-bike) | `150` |
| `costo_extra_km_eur` | decimal(5,2) | 8 | Tariffa €/km oltre soglia (nullo per e-bike) | `0.15` |
| `supplemento_km_illimitati_giorno_eur` | decimal(8,2) | 21 | Extra giornaliero km illimitati (17 righe attive auto/furgoni) | `10.00` |
| `sconto_durata_3gg_pct` | int | 0 | Sconto % per durate ≥ 3 giorni (`0`, `5`, `8`, `10`) | `5` |
| `sconto_azienda_pct` | int | 0 | Sconto % clienti azienda (`10`) | `10` |
| `sconto_max_promo_pct` | int | 0 | Tetto massimo sconto promo % (`12`, `15`, `20`) | `12` |
| `sconto_cumulabile` | bool | 0 | Cumulabilità sconti (`false`) | `false` |
| `cauzione_eur` | decimal(8,2) | 0 | Deposito cauzionale (€, `100`–`1500`) | `300.00` |
| `franchigia_danni_eur` | decimal(8,2) | 15 | Franchigia danni (€; presente sul listino 2026–2027) | `900.00` |
| `franchigia_furto_eur` | decimal(8,2) | 15 | Franchigia furto (€; presente sul listino 2026–2027) | `1200.00` |
| `supplemento_one_way_eur` | decimal(8,2) | 8 | Supplemento riconsegna in sede diversa (€; nullo per e-bike) | `25.00` |
| `tolleranza_ritardo_min` | int | 15 | Tolleranza ritardo riconsegna in minuti (`15` o `30`) | `30` |
| `penale_ritardo_ora_eur` | decimal(6,2) | 15 | Penale per ora di ritardo (€) | `10.00` |
| `aliquota_iva_pct` | decimal(4,2) | 0 | Aliquota IVA % (`22`) | `22` |
| `iva_inclusa` | bool | 0 | Indica se i prezzi sono IVA inclusa (`true`) | `true` |
| `valido_dal` | date | 0 | Inizio validità listino (`2025-11-01` o `2026-12-01`) | `2026-12-01` |
| `valido_al` | date | 0 | Fine validità listino (`2026-11-30` o `2027-12-31`) | `2027-12-31` |
| `attiva` | bool | 0 | `true` per il listino in vigore, `false` per lo storico | `true` |

---

## 3. Dataset puliti (`dai/dati_puliti/`)

I file suddivisi per sede (`<SEDE>/strutturati/*.csv` e `<SEDE>/non_strutturati/*.csv`) condividono esattamente lo schema dei tre file consolidati descritti di seguito.

### 3.1 `noleggi_tutti_pulito.csv` (11.402 righe, 41 colonne · Notebook `01`)

| Colonna | Tipo | Nulli | PII | Descrizione / Dominio | Esempio |
| --- | --- | ---: | :---: | --- | --- |
| `id_noleggio` | string PK | 0 | — | Identificativo univoco contratto (`NOL-<SEDE>-<NNNNN>`) | `NOL-ALB-00001` |
| `data_prenotazione` | date | 302 | — | Data creazione prenotazione (`YYYY-MM-DD`) | `2025-09-16` |
| `canale_prenotazione` | enum | 0 | — | `web`, `app`, `sportello`, `telefono`, `portale partner` | `web` |
| `id_veicolo` | string FK | 4 | — | Riferimento a `flotta.id_veicolo` (4 righe con mezzo sconosciuto) | `ALB-05` |
| `targa` | string | 4.070 | — | Targa stradale (nulla su e-bike e su 4 mezzi sconosciuti) | `GR153MD` |
| `tipologia_mezzo` | enum | 0 | — | `auto`, `ebike`, `furgone` | `auto` |
| `sede_ritiro` | string FK | 0 | — | Codice sede ritiro (`ALB`, `BAR`, `CAS`, `STR`, `TOR`) | `ALB` |
| `sede_riconsegna` | string FK | 0 | — | Codice sede riconsegna (diverso da ritiro nei noleggi one-way) | `ALB` |
| `data_ritiro` | date | 0 | — | Data inizio noleggio (`YYYY-MM-DD`) | `2025-11-01` |
| `ora_ritiro` | string(5) | 190 | — | Ora ritiro (`HH:MM`) | `10:16` |
| `data_riconsegna_prevista` | date | 0 | — | Data fine prevista (`YYYY-MM-DD`) | `2025-11-03` |
| `data_riconsegna_effettiva` | date | 1.434 | — | Data riconsegna reale (nulla su annullati e in corso) | `2025-11-03` |
| `ora_riconsegna_effettiva` | string(5) | 1.434 | — | Ora riconsegna reale (`HH:MM`) | `10:12` |
| `durata_giorni` | float | 0 | — | Durata contrattuale in giorni (`0.5` per mezza giornata) | `2.0` |
| `tipo_tariffa` | enum | 0 | — | `mezza giornata`, `giornaliera`, `weekend`, `settimanale`, `settimanale+giorni` | `weekend` |
| `tipo_cliente` | enum | 0 | — | `privato`, `azienda` | `privato` |
| `cliente_id` | string | 603 | Pseudo | Codice cliente DAI (`CL-<SEDE>-<NNNN>`) | `CL-ALB-0223` |
| `nominativo_cliente` | string | 0 | **Sì** | Nome/ragione sociale fittizio (cifrato in DB WSA) | `Silvia Greco` |
| `piva_cliente` | string | 8.792 | **Sì** | Partita IVA fittizia (solo aziende; cifrata in DB WSA) | `90989815862` |
| `email_cliente` | string | 481 | **Sì** | Email fittizia (cifrata + blind index in DB WSA) | `silvia.greco@example.it` |
| `telefono_cliente` | string | 55 | **Sì** | Telefono fittizio (cifrato in DB WSA) | `3302772262` |
| `comune_residenza` | string | 319 | Indir. | Comune di residenza cliente | `Barolo` |
| `km_inizio` | int | 1.453 | — | Odometro al ritiro | `32100` |
| `km_fine` | int | 1.478 | — | Odometro alla riconsegna | `32370` |
| `km_percorsi` | float | 1.489 | — | Differenza `km_fine - km_inizio` validata | `270.0` |
| `livello_carb_batt_ritiro` | int | 1.834 | — | Carburante/batteria al ritiro (`0`–`100`%) | `100` |
| `livello_carb_batt_riconsegna` | int | 1.885 | — | Carburante/batteria alla riconsegna (`0`–`100`%) | `50` |
| `extra_selezionati` | string | 7.189 | — | Elenco extra scelti (es. `kasko`, `casco`, `navigatore`) | `kasko` |
| `tariffa_base_eur` | float | 2 | — | Importo tariffa base (€) | `110.5` |
| `extra_km_eur` | float | 0 | — | Addebito km eccedenti (€) | `0.0` |
| `extra_servizi_eur` | float | 0 | — | Addebito servizi extra (€) | `0.0` |
| `penale_ritardo_eur` | float | 0 | — | Penale riconsegna tardiva (€) | `0.0` |
| `sconto_eur` | float | 0 | — | Sconto applicato (€) | `0.0` |
| `importo_totale_eur` | float | 0 | — | Totale contratto (€) | `110.5` |
| `cauzione_eur` | float | 0 | — | Cauzione applicata (€) | `600.0` |
| `metodo_pagamento` | enum | 1.238 | — | `bonifico`, `carta di credito`, `carta di debito`, `contanti`, `paypal`, `satispay` | `bonifico` |
| `stato_noleggio` | enum | 0 | — | `conclusa`, `annullata`, `in_corso` | `conclusa` |
| `danni_segnalati` | enum | 2.121 | — | `si`, `no` | `si` |
| `valutazione_cliente` | int | 5.138 | — | Rating cliente `1`–`5` | `5` |
| `note_operatore` | string | 8.163 | Testo | Annotazioni operative brevi | `mezzo sostituito all'ultimo` |
| `no_show` | enum | 0 | — | `si`, `no` (quando `si`, `stato_noleggio = annullata`) | `no` |

### 3.2 `manutenzioni_tutti_pulito.csv` (1.865 righe, 13 colonne · Notebook `02`)

| Colonna | Tipo | Nulli | Descrizione / Dominio | Esempio |
| --- | --- | ---: | --- | --- |
| `id_intervento` | string PK | 0 | Identificativo univoco intervento (`INT-<SEDE>-<NNNN>`) | `INT-ALB-0001` |
| `id_veicolo` | string FK | 1 | Riferimento a `flotta.id_veicolo` (1 riga senza mezzo, scartata in export) | `ALB-05` |
| `data_ingresso` | date | 0 | Data inizio fermo/ingresso in officina | `2025-11-03` |
| `data_uscita` | date | 12 | Data chiusura intervento (nulla esattamente sui 12 interventi `in corso`) | `2025-12-07` |
| `giorni_fermo` | float | 9 | Durata del fermo in giorni ricalcolata in pulizia | `34.0` |
| `tipo_intervento` | enum | 0 | 11 tipi: `assistenza`, `bici`, `cambio gomme estive`, `cambio gomme invernali`, `carrozzeria`, `elettrico/batteria`, `gomme`, `meccanica`, `pulizia profonda`, `tagliando`, `vetri` | `carrozzeria` |
| `descrizione_breve` | string | 43 | Descrizione intervento (43 nulli compensati in `export_app/manutenzioni.csv`) | `deformazione importante` |
| `officina` | string | 38 | Officina/carrozzeria incaricata (26 strutture) | `Carrozzeria Gallo` |
| `km_veicolo` | int | 25 | Chilometraggio veicolo all'ingresso | `32370` |
| `costo_eur` | float | 51 | Costo intervento (€) | `661.5` |
| `addebitato_cliente` | enum | 229 | `si`, `no` (danno addebitabile al cliente) | `si` |
| `id_noleggio_origine` | string FK | 706 | Noleggio che ha originato il danno/intervento (`noleggi.id_noleggio`) | `NOL-ALB-00001` |
| `stato_intervento` | enum | 0 | `chiuso` (1.853) o `in corso` (12) | `chiuso` |

### 3.3 `comunicazioni_tutti_pulito.csv` (5.033 righe, 8 colonne · Notebook `03`)

| Colonna | Tipo | Nulli | PII | Descrizione / Dominio | Esempio |
| --- | --- | ---: | :---: | --- | --- |
| `id_comunicazione` | string PK | 0 | — | Identificativo univoco messaggio (`COM-<SEDE>-<NNNNN>`) | `COM-ALB-00001` |
| `id_noleggio_corretto` | string FK | 26 | — | Noleggio recuperato/verificato tramite incrocio (concordanza 90,05% vs GT) | `NOL-ALB-00032` |
| `data_ora` | datetime | 32 | — | Timestamp ricezione normalizzato (`YYYY-MM-DD HH:MM:SS`) | `2025-10-28 00:00:00` |
| `canale` | enum | 0 | — | `email`, `whatsapp`, `sms`, `modulo_web`, `telefonata_trascritta`, `nota_tecnico`, `nota_operatore` | `whatsapp` |
| `mittente_tipo` | enum | 0 | — | `cliente` (3.499), `tecnico` (1.354), `operatore` (180) | `cliente` |
| `mittente` | string | 0 | **Sì** | Email, telefono o identificativo mittente fittizio | `3202938527` |
| `oggetto_clean` | string | 3.211 | Testo | Oggetto normalizzato (encoding/spazi puliti) | `disponibilita'` |
| `testo_clean` | string | 3 | Testo | Corpo messaggio normalizzato (encoding/HTML puliti; può contenere firme/header prima di `rimuovi_pii`) | `ho la patente da 1 anno...` |

---

## 4. Export pronti per l'app WSA (`dai/export_app/`)

Generati dai notebook `04_export_app.ipynb`, `05_classificatore_comunicazioni.ipynb` e `06_previsione_domanda.ipynb`, e importati in un unico comando da `python -m app.import_dai /dai --analytics`.

### 4.1 `veicoli.csv` (150 righe, 6 colonne · Notebook `04`)

| Colonna | Tipo | Nulli | Vincolo / Destinazione DB | Esempio |
| --- | --- | ---: | --- | --- |
| `sede` | string | 0 | Nome sede senza prefisso `Buby Rent ` → `sedi.nome` | `Torino Lingotto` |
| `citta` | string | 0 | Comune sede → `sedi.citta` | `Torino` |
| `tipo` | enum | 0 | `auto`, `furgone`, `ebike` → `veicoli.tipo` | `auto` |
| `targa` | string UK | 0 | Univoca (`targa` o `codice_asset` per e-bike) → `veicoli.targa` | `GL305PT` |
| `stato` | enum | 0 | `STATI_VEICOLO` (aggiornato in import da noleggi/manutenzioni `in_corso`) | `disponibile` |
| `km` | int | 0 | `max(km_iniziali, max(km_fine))` → `veicoli.km` | `104191` |

*Arricchimento automatico in `import_dai.py`:* unisce `dai/files/flotta_con_tariffe.csv` su `targa`/`codice_asset` per valorizzare `codice_veicolo`, `codice_asset`, `marca`, `modello`, `tipologia`, `alimentazione`, `posti`, `anno_immatricolazione`, `km_iniziali` e risolvere `tariffa_id`.

### 4.2 `prenotazioni.csv` (11.306 righe, 7 colonne · Notebook `04`)

Righe escluse rispetto a `noleggi_tutti_pulito.csv` (11.402): 92 email non recuperabili + 4 veicoli sconosciuti.

| Colonna | Tipo | Nulli | PII | Vincolo / Destinazione DB | Esempio |
| --- | --- | ---: | :---: | --- | --- |
| `codice_esterno` | string UK | 0 | — | `id_noleggio` DAI → `prenotazioni.codice_esterno` (chiave di idempotenza e join) | `NOL-ALB-00001` |
| `email_cliente` | string | 0 | **Sì** | Validata via regex; cifrata + `email_idx` in `clienti` | `silvia.greco@example.it` |
| `nome_cliente` | string | 0 | **Sì** | Cifrato in `clienti.nome` | `Silvia Greco` |
| `targa` | string FK | 0 | — | Risolta su `veicoli.targa` | `GR153MD` |
| `inizio` | datetime | 0 | — | `YYYY-MM-DD HH:MM` (default ora `00:00` se mancante) | `2025-11-01 10:16` |
| `fine` | datetime | 0 | — | `YYYY-MM-DD HH:MM` (`fine > inizio`; default `23:59`) | `2025-11-03 10:12` |
| `stato` | enum | 0 | — | `conclusa`, `annullata`, `in_corso` (no-show → `annullata`) | `conclusa` |

### 4.3 `manutenzioni.csv` (1.864 righe, 13 colonne · Notebook `04`)

Righe escluse rispetto a `manutenzioni_tutti_pulito.csv` (1.865): 1 riga priva di `id_veicolo`.

| Colonna | Tipo | Nulli | Vincolo / Destinazione DB | Esempio |
| --- | --- | ---: | --- | --- |
| `codice_esterno` | string UK | 0 | `id_intervento` DAI → `manutenzioni.codice_esterno` (chiave di idempotenza) | `INT-ALB-0001` |
| `targa` | string FK | 0 | Targa o `codice_asset` → `veicoli.id` | `GR153MD` |
| `codice_veicolo` | string | 0 | Fallback lookup su `veicoli.codice_veicolo` | `ALB-05` |
| `codice_prenotazione_origine` | string FK | 705 | Risolto su `prenotazioni.codice_esterno` → `manutenzioni.prenotazione_origine_id` | `NOL-ALB-00001` |
| `tipo_intervento` | string(50) | 0 | 11 tipi intervento → `manutenzioni.tipo_intervento` | `carrozzeria` |
| `officina` | string(100) | 38 | Officina/carrozzeria → `manutenzioni.officina` | `Carrozzeria Gallo` |
| `descrizione` | string(500) | 0 | `descrizione_breve` o fallback `Intervento <tipo_intervento>` | `deformazione importante` |
| `stato` | enum | 0 | `completata` (1.852) o `in_corso` (12; imposta veicolo `in_manutenzione` se `disponibile`) | `completata` |
| `inizio` | date | 0 | `YYYY-MM-DD` → `manutenzioni.inizio` | `2025-11-03` |
| `fine` | date | 12 | `YYYY-MM-DD` (`>= inizio`; nullo sui 12 interventi `in_corso`) | `2025-12-07` |
| `km_veicolo` | int | 25 | Odometro all'ingresso → `manutenzioni.km_veicolo` | `32370` |
| `costo_eur` | decimal(10,2) | 51 | Costo intervento (€) → `manutenzioni.costo_eur` | `661.5` |
| `addebitato_cliente` | bool | 0 | `True` / `False` → `manutenzioni.addebitato_cliente` | `True` |

### 4.4 `segnalazioni.csv` (3.439 righe, 12 colonne · Notebook `04` + `05`)

Messaggi dei soli clienti collegati a un noleggio (scartate 36 righe senza email, testo o data). Le colonne NLP (`categoria`, `urgenza`, `sintesi`, `targa_estratta`) sono compilate dal notebook `05` senza data leakage (predizioni held-out sul `test` + 5-fold out-of-fold sul `train`).

| Colonna | Tipo | Nulli | PII | Vincolo / Destinazione DB | Esempio |
| --- | --- | ---: | :---: | --- | --- |
| `codice_esterno` | string UK | 0 | — | `id_comunicazione` → `segnalazioni.codice_esterno` | `COM-ALB-00001` |
| `codice_prenotazione` | string FK | 0 | — | Risolto su `prenotazioni.codice_esterno` → `segnalazioni.prenotazione_id` | `NOL-ALB-00032` |
| `canale` | enum | 0 | — | `email`, `whatsapp`, `sms`, `modulo_web`, `telefonata_trascritta` | `whatsapp` |
| `email_mittente` | string | 0 | **Sì** | Risolta via blind index su `clienti.email_idx` (non salvata in chiaro) | `elisa.ferrari@example.it` |
| `oggetto` | string(200) | 1.645 | Testo | Oggetto messaggio → `segnalazioni.oggetto` | `disponibilita'` |
| `testo` | string(2000) | 0 | Testo | Corpo su riga singola → `segnalazioni.testo` (indicizzato FTS italiano su PG) | `ho la patente da 1 anno...` |
| `ricevuta_il` | datetime | 0 | — | `YYYY-MM-DD HH:MM:SS` → `segnalazioni.creato_il` | `2025-10-28 00:00:00` |
| `targa` | string FK | 0 | — | Veicolo del noleggio collegato → `segnalazioni.veicolo_id` | `EB-ALB-001` |
| `categoria` | enum | 0 | — | Categoria app predetta: `danno` (482), `guasto` (244), `altro` (2.713) | `altro` |
| `urgenza` | enum | 0 | — | Urgenza predetta: `bassa` (2.676), `media` (572), `alta` (191) | `bassa` |
| `sintesi` | string(140) | 0 | No (depurata) | Sintesi estrattiva priva di PII (0 email residue); sostituibile con RAG+LLM | `Ho la patente da 1 anno, posso noleggiare un'auto?` |
| `targa_estratta` | string | 2.310 | — | Targa/asset estratta dal testo libero via regex (presente su 1.129 righe) | `EB-ALB-001` |

### 4.5 `classificazioni_segnalazioni.csv` (3.439 righe, 8 colonne · Notebook `05`)

Importato in `classificazioni_segnalazione` con `python -m app.import_dai /dai --analytics` (upsert idempotente su `segnalazione_id` risolto tramite `codice_esterno`).

| Colonna | Tipo | Nulli | Descrizione / Destinazione DB | Esempio |
| --- | --- | ---: | --- | --- |
| `codice_esterno` | string FK | 0 | Riferimento a `segnalazioni.codice_esterno` | `COM-ALB-00001` |
| `categoria` | enum | 0 | Categoria app (`danno`, `guasto`, `altro`) → `categoria_prevista` | `altro` |
| `categoria_dettagliata` | enum | 0 | Una delle 16 categorie DAI → salvata in `features_estratte` JSON | `richiesta_info` |
| `urgenza` | enum | 0 | `bassa`, `media`, `alta` → `urgenza_prevista` | `bassa` |
| `confidence` | float [0,1] | 0 | Probabilità classe predetta (`predict_proba.max()`, out-of-sample) → `confidence_score` | `0.9139` |
| `modello` | string | 0 | Versione classificatore → `modello_utilizzato` | `tfidf_logreg_v1` |
| `sintesi` | string | 0 | Sintesi depurata da PII → salvata in `features_estratte` JSON | `Ho la patente da 1 anno...` |
| `targa_estratta` | string | 2.310 | Targa estratta dal testo (se presente) → salvata in `features_estratte` JSON | `EB-ALB-001` |

### 4.6 `previsioni_prezzo.csv` (60 righe, 14 colonne · Notebook `06`)

Previsioni settimanali di prezzo dinamico consigliato (5 sedi × 3 tipi veicolo × 4 settimane `2026-11-09` → `2026-12-06`), derivate dalle tariffe stagionali DAI ponderate sulla flotta e dalla pressione di domanda prevista dal modello `ridge_v1` (±15% max). Importato in `previsioni_prezzo` con `--analytics` (upsert idempotente).

| Colonna | Tipo | Nulli | Descrizione / Destinazione DB | Esempio |
| --- | --- | ---: | --- | --- |
| `sede` | string FK | 0 | Nome sede app → risolta su `sedi.id` | `Alba` |
| `id_sede` | string | 0 | Codice sede (`ALB`, `BAR`, `CAS`, `STR`, `TOR`) | `ALB` |
| `veicolo_tipo` | enum | 0 | `auto`, `furgone`, `ebike` → `previsioni_prezzo.veicolo_tipo` | `auto` |
| `data_inizio` | datetime | 0 | Inizio settimana prevista (`YYYY-MM-DDT00:00:00`) | `2026-11-09T00:00:00` |
| `data_fine` | datetime | 0 | Fine settimana prevista (`YYYY-MM-DDT23:59:59`) | `2026-11-15T23:59:59` |
| `prezzo_giornaliero` | float | 0 | Tariffa giornaliera consigliata (€) → `prezzo_giornaliero_previsto` | `51.24` |
| `prezzo_settimanale` | float | 0 | Tariffa settimanale consigliata (€) → `prezzo_settimanale_previsto` | `307.44` |
| `confidence` | float [0,1] | 0 | `clip(1 - WAPE_gruppo, 0.55, 0.95)` da backtest `ridge_v1` → `confidence_score` | `0.8645` |
| `modello` | string | 0 | Versione modello pricing → `modello_utilizzato` | `ridge_pricing_v1` |
| `noleggi_previsti` | float | 0 | Domanda settimanale prevista (`ridge_v1`) → in `features_input` JSON | `16.8` |
| `domanda_media_storica` | float | 0 | Media settimanale storica dello stesso `(sede, tipo)` → in `features_input` JSON | `15.68` |
| `fattore_stagionale` | float | 0 | Coefficiente stagionale medio da `tariffe.csv` → in `features_input` JSON | `0.85` |
| `fattore_domanda` | float | 0 | Moltiplicatore domanda `clip(1 + 0.15*(pred/media - 1), 0.85, 1.15)` → in `features_input` JSON | `1.0103` |
| `tariffa_base_giorno_eur` | float | 0 | Tariffa giornaliera media stagionale della flotta (€) → in `features_input` JSON | `50.72` |

---

## 5. KPI e output dei modelli (`dai/kpi/` e `dai/modelli/`)

### 5.1 `kpi_sede_mese.csv` (65 righe, 18 colonne · Notebook `07` → tabella `kpi_sede_mese`)

Granularità: 1 riga per `(sede, mese)` sui 13 mesi `2025-11` → `2026-11`.

| Colonna | Tipo | Nulli | Formula / Descrizione | Esempio |
| --- | --- | ---: | --- | --- |
| `id_sede` | string | 0 | Codice sede (`ALB`, `BAR`, `CAS`, `STR`, `TOR`) | `ALB` |
| `sede` | string | 0 | Nome sede app | `Alba` |
| `mese` | string(7) | 0 | Mese di riferimento `YYYY-MM` | `2025-11` |
| `n_veicoli` | int | 0 | Dimensione flotta sede | `26` |
| `noleggi_totali` | int | 0 | Tutti i contratti nel mese (inclusi annullati) | `162` |
| `noleggi_effettivi` | int | 0 | Noleggi con `stato_noleggio != 'annullata'` | `135` |
| `ricavi_eur` | float | 0 | Somma `importo_totale_eur` dei noleggi effettivi (€) | `18246.44` |
| `ricavo_medio_eur` | float | 0 | `ricavi_eur / noleggi_effettivi` (€) | `135.16` |
| `giorni_noleggiati` | float | 0 | Somma `durata_giorni` effettivi | `376.0` |
| `giorni_flotta` | int | 0 | `n_veicoli × giorni_del_mese` | `780` |
| `giorni_fermo` | float | 0 | Somma giorni di fermo per manutenzione nel mese | `129.0` |
| `tasso_utilizzo_%` | float | 0 | `giorni_noleggiati / giorni_flotta × 100` | `48.21` |
| `tasso_utilizzo_netto_%` | float | 0 | `giorni_noleggiati / (giorni_flotta - giorni_fermo) × 100` | `57.76` |
| `tasso_annullamento_%` | float | 0 | `% noleggi annullati su noleggi_totali` | `16.67` |
| `tasso_no_show_%` | float | 0 | `% noleggi no_show su noleggi_totali` | `5.56` |
| `interventi_manut` | int | 0 | Numero interventi di manutenzione aperti nel mese | `38` |
| `costo_manut_eur` | float | 0 | Somma `costo_eur` manutenzioni nel mese (€) | `9844.74` |
| `valutazione_media` | float | 0 | Media `valutazione_cliente` (scala `1`–`5`) | `4.21` |

### 5.2 `kpi_riepilogo_sedi.csv` (6 righe, 18 colonne · Notebook `07`)

Scorecard sull'intero periodo (5 sedi + riga `TOTALE`). Colonne aggiuntive rispetto a `kpi_sede_mese.csv`: `fermo_flotta_%` (`giorni_fermo / giorni_flotta × 100`), `ricavo_per_veicolo_eur`, `costo_manut_per_veicolo_eur`, `costo_manut_per_100km_eur`, `saldo_one_way` (ingressi meno uscite one-way; es. `TOR = -23`, `STR = +11`).

### 5.3 `kpi_manutenzioni_tipo.csv` (55 righe, 9 colonne · Notebook `07`)

Granularità: `(id_sede, tipo_intervento)` — 5 sedi × 11 tipi intervento. Colonne: `id_sede`, `sede`, `tipo_intervento`, `interventi` (int), `giorni_fermo` (float), `fermo_medio_gg` (float), `costo_totale_eur` (float), `costo_medio_eur` (float), `pct_addebitato_cliente` (float `%`).

### 5.4 `previsioni.csv` (60 righe, 5 colonne · Notebook `06` → tabella `previsioni_domanda`)

| Colonna | Tipo | Nulli | Descrizione | Esempio |
| --- | --- | ---: | --- | --- |
| `sede` | string | 0 | Nome sede app (`Alba`, `Bardonecchia`, `Casale Monferrato`, `Stresa`, `Torino Lingotto`) | `Alba` |
| `tipo_veicolo` | enum | 0 | `auto`, `ebike`, `furgone` | `auto` |
| `settimana_inizio` | date | 0 | Lunedì della settimana prevista (`2026-11-09`..`2026-11-30`) | `2026-11-09` |
| `noleggi_previsti` | float | 0 | Numero noleggi effettivi stimati (`>= 0`) | `16.8` |
| `modello_versione` | string | 0 | Versione del modello selezionato | `ridge_v1` |

File di supporto e validazione in `dai/modelli/`:
- **`predizioni_domanda_test.csv`** (120 righe, 9 colonne): backtest sulle 8 settimane held-out (`2026-09-14`..`2026-11-02`) con `id_sede`, `tipo_veicolo`, `settimana_inizio`, `noleggi` (reali), `roll_mean_4` (baseline), `sede`, `pred_1step`, `pred_4w_ricorsivo`, `modello_versione`.
- **`split_comunicazioni.csv`** (5.033 righe, 2 colonne): split stratificato congelato (`id_comunicazione`, `split` ∈ `{train, test}`, 4.026 train / 1.007 test).
- **`predizioni_baseline_test.csv`** (1.007 righe, 13 colonne): valutazione baseline NLP sul solo `test` (`id_comunicazione`, `split`, `mittente_tipo`, `canale`, `lingua`, `categoria` GT, `gravita` GT, `cat_base`, `cat_app_base`, `urg_base`, `targa_regex`, `conf_cat_base`, `modello_versione`).
- **`campione_verifica_umana.csv`** (50 righe, 18 colonne): campione stratificato riproducibile (`SEED=42`) del test set privo di PII e di colonne ground truth (revisione cieca di Felipe): copre tutte le 16 categorie, 7 canali, 3 urgenze, lingue estere e tutti i 6 errori di test, con colonne vuote `esito_categoria`, `esito_urgenza`, `esito_sintesi`, `esito_targa`, `note_revisore`.

---

## 6. Export inverso pseudonimizzato WSA → DAI (`app.export_dai`)

Prodotto da `python -m app.export_dai --out-dir <cartella>` ([export_dai.py](../buby-rent/api/app/export_dai.py)). Nessun nome, email, telefono, CF o IBAN esce dal database applicativo.

- **`prenotazioni_pseudonimizzate.csv`** (10 colonne): `prenotazione_id`, `cliente_id` (intero opaco, senza anagrafica), `targa`, `sede_ritiro`, `sede_riconsegna`, `inizio`, `fine`, `stato`, `canale`, `formula_tariffa`.
- **`segnalazioni_pseudonimizzate.csv`** (6 colonne): `segnalazione_id`, `cliente_id`, `targa`, `categoria`, `testo_pseudonimizzato` (email, telefoni, CF e IBAN sostituiti da `[rimosso]`), `creato_il`.

---

## 7. Domini e tabelle di decodifica

### Stati applicativi (`buby-rent/api/app/models.py`)

| Entità | Valori ammessi | Note |
| --- | --- | --- |
| `Veicolo.tipo` | `auto`, `furgone`, `ebike` | `e-bike` (DAI) → `ebike` (app) |
| `Veicolo.stato` | `disponibile`, `prenotato`, `noleggiato`, `in_manutenzione`, `danneggiato`, `in_trasferimento` | Gli ultimi 3 bloccano la disponibilità |
| `Prenotazione.stato` | `richiesta`, `confermata`, `in_corso`, `conclusa`, `annullata` | I primi 3 sono `STATI_ATTIVI` |
| `Manutenzione.stato` | `programmata`, `in_corso`, `completata`, `annullata` | `chiuso` (DAI) → `completata`; `in corso` → `in_corso` |
| `Trasferimento.stato` | `programmato`, `in_corso`, `completato`, `annullato` | `programmato`/`in_corso` bloccano la disponibilità nel periodo |
| `Utente.ruolo` | `cliente`, `operatore`, `ceo`, `admin` | Letto dal DB a ogni richiesta |

### Mappatura 16 categorie comunicazioni DAI → 3 categorie app WSA

| Categoria DAI (16) | Categoria app (`Segnalazione.categoria`) | Urgenze ammesse |
| --- | --- | --- |
| `danno_carrozzeria`, `incidente_sinistro`, `foratura` | `danno` | `bassa`, `media`, `alta` |
| `guasto_meccanico`, `guasto_elettrico_batteria`, `assistenza_stradale` | `guasto` | `bassa`, `media`, `alta` |
| `furto_smarrimento`, `pulizia_igiene`, `ritardo_riconsegna`, `reclamo_addebito`, `richiesta_info`, `modifica_prenotazione`, `cancellazione`, `multa_ztl_pedaggio`, `oggetto_dimenticato`, `feedback_positivo` | `altro` | `bassa`, `media`, `alta` |

### Protezione dei dati personali (GDPR)

- **Cifrati nel DB (`StringaCifrata`, Fernet):** `Cliente` (`nome`, `email`, `telefono`, `piva`), `Utente` (`email`, `mfa_secret`), `ComunicazioneInterna.testo`, `EmailDaInviare` (`destinatario`, `oggetto`, `corpo`). Ricerca email tramite blind index HMAC-SHA256 (`email_idx`).
- **In chiaro (scelta documentata):** `Segnalazione.testo` (per consentire ricerca full-text `to_tsvector('italian', testo)` con indice GIN), `Ispezione.note`, `Manutenzione.descrizione`, `Trasferimento.note`. Prima di passare testi liberi a modelli/LLM vengono applicati gli scrubber PII (`rimuovi_pii` in `05` e `sana_testo` in `export_dai.py`).
