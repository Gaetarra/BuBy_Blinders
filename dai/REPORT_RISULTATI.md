# Report dei risultati – Team DAI (Buby Rent)

**Progetto:** Laboratorio Integrato ITS Academy ICT Piemonte · Caso 3 – Trasporti con noleggi (**Buby Rent**)  
**Percorso:** Data Analyst e AI Specialist (DAI) in integrazione con Web Solutions Architect (WSA)  
**Periodo analizzato:** 01/11/2025 – 10/11/2026 (375 giorni; 5 sedi: `TOR`, `ALB`, `BAR`, `STR`, `CAS`)  
**Data redazione:** 17 dicembre 2026 (target consegna finale: 22 gennaio 2027)  
**Fonti verificate:** notebook `01`–`07` in `dai/dati/Notebooks_Buby_Rent/`, CSV in `dai/kpi/`, `dai/modelli/`, `dai/export_app/`, [`DIZIONARIO_DATI.md`](./DIZIONARIO_DATI.md) e [`../docs/CONTRATTO-DATI.md`](../docs/CONTRATTO-DATI.md).

> **Nota sulla natura dei dati:** tutti i dati sono sintetici (nessuna persona o azienda reale), ma progettati e trattati con le stesse regole di qualità, sicurezza e GDPR di un contesto produttivo. I file di `_ground_truth/` non sono mai entrati nella pulizia né nell'addestramento dei modelli e sono stati usati esclusivamente per la valutazione.

---

## 1. Sintesi esecutiva

Il lavoro del team DAI risponde direttamente ai due obiettivi analitici e AI del Caso 3:

1. **Prevedere la domanda per sede e periodo e migliorare l'utilizzo della flotta**
   - Su **150 veicoli** e **9.999 noleggi effettivi** (11.402 prenotazioni totali pulite), Buby Rent genera **€1.697.233,49** di ricavi con un tasso di utilizzo medio del **47,8%** (`58,8%` sulle auto, `46,2%` sui furgoni, ma solo **`22,5%` sulle e-bike**).
   - La domanda presenta forti stagionalità differenziate per sede (Alba picco in ottobre `59,7%` per la Fiera del Tartufo; Stresa e Bardonecchia picco estivo `56,3%` / `56,1%` più inverno sci su Bardonecchia; Torino Lingotto più stabile tra `43,7%` e `55,0%`).
   - I noleggi one-way (184 effettivi) creano uno **sbilanciamento strutturale** con deflusso netto di **`-23` veicoli da Torino Lingotto** verso Stresa (`+11`), Alba (`+7`) e Bardonecchia (`+6`).
   - Il modello predittivo selezionato (**Ridge**, `ridge_v1`) raggiunge su orizzonte ricorsivo a 4 settimane un errore aggregato per sede di **MAE 5,12 noleggi/sett (WAPE 12,5%)**, migliorando del **-11,1%** il MAE rispetto alla baseline media mobile 4 settimane (`5,76`, WAPE `14,0%`). Da `ridge_v1` sono state derivate anche 60 previsioni settimanali di prezzo (`ridge_pricing_v1`).

2. **Classificare danni e richieste di assistenza e ridurre i tempi di fermo**
   - Le **1.865 manutenzioni** generano **7.009 giorni di fermo flotta** (`12,5%` dei giorni-flotta totali) e **€547.761,95** di costi (`€3.651,75/veicolo`, `€20,31/100 km`).
   - Gli interventi di **`carrozzeria`** pesano da soli per il **38,9% di tutti i giorni di fermo** (`2.726` giorni, media `7,06` gg/intervento) e il **39,2% dei costi** (`€214.939,70`). Inoltre, in presenza di danni la valutazione media del cliente scende da **4,16** a **3,46/5** (`-0,70` punti).
   - Su **5.033 comunicazioni pulite**, la pipeline NLP (depurazione PII verificata + **Baseline TF-IDF + Logistic Regression** confrontata offline con **RAG k-NN `char_wb`** sullo split congelato `4.026 train / 1.007 test`) raggiunge **99,40% di accuracy** (`0,9911` macro-F1) sulle 16 categorie dettagliate e **0,9991 macro-F1** sulle 3 categorie applicative (`danno`, `guasto`, `altro`). Il classificatore **RAG k-NN offline** raggiunge **Retrieval Recall@5 = 99,50%** e supera la baseline sull'urgenza (**86,99%** vs `82,92%`, `91,62%` sui soli clienti).
   - Tutte le **3.439 segnalazioni cliente** sono state classificate senza data leakage (test hold-out + 5-fold out-of-fold su train), corredate di **sintesi estrattiva PII-free** e **`targa_estratta`** (coerente al `99,38%` con il veicolo associato), e integrate end-to-end nell'applicazione WSA con **0 scarti**.

### Cruscotti sintetici di consegna

| Area | Artefatto / Notebook | Risultato chiave | Stato integrazione WSA |
| --- | --- | --- | --- |
| Pulizia dati strutturati e testi | `01`, `02`, `03`, `04` | 11.402 noleggi, 1.865 manutenzioni, 5.033 comunicazioni pulite | Integrato (`import_dai.py`, **0 scarti**) |
| KPI aziendali flotta | `07_kpi_flotta.ipynb` + `dai/kpi/*.csv` | 8/8 KPI calcolati (65 righe sede×mese, 55 tipi manut., scorecard) | Integrato (`GET /analytics/kpi/*`, dashboard CEO/admin) |
| Previsione domanda e pricing | `06_previsione_domanda.ipynb` + `previsioni*.csv` | `ridge_v1` WAPE sede **12,5%**; 60 previsioni domanda + 60 prezzo | Integrato (`GET /analytics/previsioni*`, grafico dashboard) |
| NLP, RAG e sintesi | `05_classificatore_comunicazioni.ipynb` | Acc. 16 cat. **99,40%**; RAG Recall@5 **99,50%**; 3.439 sintesi PII-free + `classificatore_v1.json.gz` live | Integrato batch (`segnalazioni.csv` + `classificazioni_segnalazioni.csv`, 0 scarti) + **live** (`services/classificatore.py`) |
| Documentazione & Audit | `DIZIONARIO_DATI.md`, `CONTRATTO-DATI.md`, `campione_verifica_umana.csv` | 23 dataset documentati; 50 casi pronti per revisione cieca Felipe | Audit tecnico completato; firma umana da completare pre-demo |

---

## 2. Qualità dei dati e pipeline di pulizia (Notebook `01`–`04`)

### 2.1 Volumi grezzi, puliti ed esportati verso l'app

I dati grezzi delle 5 sedi (`dai/dati/buby_rent_dati_sporchi/`) contengono **58.463 difetti iniettati** loggati (`56.156` sui noleggi, `2.215` sulle manutenzioni, `92` comunicazioni duplicate reinviate), oltre a varianti lessicali, formati data misti (inclusi `mm/dd/yyyy` ambigui), importi x10 o negativi, `km_fine < km_inizio`, targhe al posto degli ID veicolo, encoding corrotti e PII nei testi liberi.

| Dataset | Righe grezze | Duplicati rimossi | Righe pulite (`dati_puliti/`) | Esportate in `export_app/` | Motivo scarto nell'export app |
| --- | ---: | ---: | ---: | ---: | --- |
| `noleggi` | 11.736 | 334 | 11.402 | **11.306** | 88 senza email cliente recuperabile, 4 con `id_veicolo` non associabile (e relative intersezioni) |
| `manutenzioni` | 1.906 | 41 | 1.865 | **1.864** | 1 intervento con `id_veicolo` non recuperabile |
| `comunicazioni` → `segnalazioni` | 5.125 | 92 | 5.033 | **3.439** | Escluse 1.534 note interne (`tecnico`: 1.354, `operatore`: 180) e 60 messaggi cliente senza email mittente/noleggio |
| Anagrafiche (`flotta`, `tariffe`) | 150 + 38 | 0 | 150 + 38 | **150 + 38** | Nessuno scarto (`ebike` mappate con `codice_asset` come `targa`) |

### 2.2 Qualità del collegamento comunicazioni → noleggi

Il notebook `03_data_comunicazioni.ipynb` ricostruisce `id_noleggio_corretto` incrociando mittente, data e targa/veicolo senza consultare `_ground_truth/`. La validazione finale contro `ground_truth_comunicazioni_*.csv` registra **90,09%** di concordanza globale (`ALB` 90,4%, `BAR` 90,0%, `CAS` 90,7%, `STR` 89,8%, `TOR` 89,8%).

- **Limite noto:** il ~9,9% di scostamento riguarda principalmente le `richiesta_info` (che nel ground truth non hanno noleggio associato ma vengono agganciate dall'euristica a un noleggio temporalmente vicino dello stesso cliente). Ora che `05` produce la categoria predetta, in un'eventuale iterazione futura è possibile azzerare il collegamento per `richiesta_info` (portando la concordanza intorno al ~95%, come annotato in `dai/README.md` §4).

### 2.3 Spot-check tecnico su difetti strutturati (raw → clean)

Verifica puntuale eseguita confrontando i CSV grezzi di `ALB` con `dati_puliti/ALB/` sui difetti critici registrati in `_ground_truth/log_difetti_strutturati_ALB.csv`:

| Record | Tabella | Tipo difetto | Valore grezzo | Valore pulito | Esito |
| --- | --- | --- | --- | --- | --- |
| `NOL-ALB-00185` | `noleggi` | `importo_x10` | `765,00` | `76.5` | Risolto |
| `NOL-ALB-00041` | `noleggi` | `importo_negativo` | `-12,75` | `12.75` | Risolto |
| `NOL-ALB-00074` | `noleggi` | `minore_di_km_inizio` | `33.335` | `33611` | Risolto |
| `NOL-ALB-00109` | `noleggi` | `targa_al_posto_dell_id` | `GJ812NP` | `ALB-04` | Risolto |
| `NOL-ALB-00290` | `noleggi` | `anno_errato_riconsegna_prima_del_ritiro` | `2025-03-25` | `2026-03-25` | Risolto |
| `NOL-ALB-00103` | `noleggi` | `fuori_scala` (`valutazione_cliente`) | `10` | `NaN` | Risolto |
| `NOL-ALB-00031` | `noleggi` | `senza_chiocciola` (`email_cliente`) | `mbosioexample.org` | `mbosio@example.org` | Risolto |
| `INT-ALB-0001` | `manutenzioni` | `importo_x10` + formato data/tipo | `03/11/2025`, `CARROZZERIA`, `6615,00 €` | `2025-11-03`, `carrozzeria`, `661.5` | Risolto |
| `INT-ALB-0002` | `manutenzioni` | `minuscolo` + data breve | `alb-07`, `06/11/25` | `ALB-07`, `2025-11-06` | Risolto |
| `INT-ALB-0003` | `manutenzioni` | `targa_al_posto_dell_id` + simbolo € | `GJ812NP`, `Gomme`, `146,00 €` | `ALB-04`, `gomme`, `146.0` | Risolto |

---

## 3. Analisi KPI della flotta (Notebook `07`)

Sono stati definiti e calcolati tutti gli **8 KPI** previsti in `dai/README.md` §5 su periodo 01/11/2025 – 10/11/2026 (`dai/kpi/kpi_riepilogo_sedi.csv`, `kpi_sede_mese.csv`, `kpi_manutenzioni_tipo.csv`).

### 3.1 Scorecard delle 5 sedi

| Sede | Veicoli | Noleggi eff. (tot.) | Utilizzo (%) | Giorni fermo (% flotta) | Ricavi (€) | Ricavo medio (€) | Ricavo/veic. (€) | Costo manut. (€) | Manut./100 km (€) | Annull. / No-show (%) | Saldo one-way | Rating |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Torino Lingotto (`TOR`)** | 52 | 3.422 (3.899) | **50,6%** | 2.633 (13,5%) | **624.363,14** | 182,99 | 12.006,98 | 194.601,70 | 20,25 | 12,2 / 2,4 | **-23** | 4,10 |
| **Bardonecchia (`BAR`)** | 24 | 1.498 (1.701) | 45,7% | 978 (10,9%) | 319.109,62 | **213,74** | **13.296,23** | 76.153,98 | 19,39 | 11,9 / 2,8 | +6 | 4,12 |
| **Stresa (`STR`)** | 26 | 1.800 (2.059) | 46,5% | 1.096 (11,2%) | 276.453,58 | 153,84 | 10.632,83 | 88.328,01 | 18,62 | 12,6 / 1,9 | **+11** | 4,10 |
| **Alba (`ALB`)** | 26 | 1.763 (2.015) | 47,2% | 1.275 (13,1%) | 271.326,74 | 154,60 | 10.435,64 | 100.260,25 | 20,20 | 12,5 / 2,1 | +7 | **4,14** |
| **Casale M.to (`CAS`)** | 22 | 1.516 (1.728) | 45,7% | 1.026 (12,4%) | 205.980,41 | 136,32 | 9.362,75 | 88.377,01 | **23,68** | 12,3 / 2,3 | -1 | 4,10 |
| **TOTALE** | **150** | **9.999 (11.402)** | **47,8%** | **7.009 (12,5%)** | **1.697.233,49** | **170,27** | **11.314,89** | **547.761,95** | **20,31** | **12,3 / 2,3** | **0** | **4,11** |

### 3.2 Utilizzo per tipo di veicolo e stagionalità

- **Divario per categoria di mezzo:** le **auto** lavorano vicino al 60% su tutte le sedi (`57,7%`–`59,7%`), i **furgoni** tra `42,9%` (`BAR`) e `47,8%` (`TOR`), mentre le **e-bike** restano stabilmente sotto un quarto della capacità (**`19,4%` a Bardonecchia, `22,5%` a Casale, `22,8%` ad Alba, `23,5%` a Torino, `24,0%` a Stresa**).
- **Stagionalità complementare tra sedi** (escludendo novembre 2026 parziale, 10 giorni):
  - **Alba (`ALB`):** picco **ottobre 2026 (`59,7%`, €30.975)** vs minimo gennaio (`31,9%`, €14.285).
  - **Stresa (`STR`):** picco **agosto 2026 (`56,3%`, €29.397)** vs minimo gennaio (`29,4%`, €13.336).
  - **Bardonecchia (`BAR`):** doppia stagione (inverno sci + picco estivo MTB **agosto 2026 `56,1%`, €37.136**) vs minimo spalla maggio (`37,2%`, €18.763) — genera il **ricavo medio per veicolo più alto del gruppo (`€13.296`)**.
  - **Casale Monferrato (`CAS`):** picco **settembre 2026 (`63,8%`, €26.136)** vs minimo gennaio (`36,5%`).
  - **Torino Lingotto (`TOR`):** domanda più regolare (`43,7%` in febbraio – `55,0%` in maggio), cuore volumetrico del business (`36,8%` dei ricavi totali).
- **Canali di prenotazione:** il tasso di annullamento oscilla tra **11,5%** (`sportello`) e **13,1%** (`portale partner`); il no-show è omogeneo tra **1,8%** (`portale partner`) e **2,4%** (`web`/`app`).

### 3.3 Manutenzioni, fermi e recupero costi

| Tipo intervento | Interventi | Giorni fermo | % fermo tot. | Fermo medio (gg) | Costo totale (€) | % costo tot. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Carrozzeria** | 386 | **2.726** | **38,9%** | **7,06** | **214.939,70** | **39,2%** |
| Bici | 196 | 823 | 11,7% | 4,20 | 39.496,72 | 7,2% |
| Tagliando | 416 | 671 | 9,6% | 1,61 | 66.101,05 | 12,1% |
| Gomme | 146 | 611 | 8,7% | 4,18 | 52.910,47 | 9,7% |
| Meccanica | 151 | 586 | 8,4% | 3,88 | 55.475,31 | 10,1% |
| Elettrico/batteria | 93 | 456 | 6,5% | 4,90 | 34.402,07 | 6,3% |
| Assistenza | 82 | 332 | 4,7% | 4,05 | 31.585,57 | 5,8% |
| Vetri | 54 | 305 | 4,4% | 5,65 | 26.841,96 | 4,9% |
| Pulizia profonda | 126 | 240 | 3,4% | 1,90 | 9.757,91 | 1,8% |
| Cambio gomme (est./inv.) | 214 | 258 | 3,7% | 1,21 | 16.210,19 | 2,9% |
| **Totale (associati a flotta)** | **1.864** | **7.008** | **100%** | **3,76** | **547.720,95** | **100%** |

*(+1 intervento privo di `id_veicolo`, costo €41,00, fermo 1 gg → totale complessivo €547.761,95 e 7.009 gg).*

- **Recupero economico dei danni:** sui €547.761,95 totali, **€126.832,36** (`23,2%`, 385 interventi) risultano addebitati al cliente, **€354.002,05** (`64,6%`, 1.214 interventi) a carico Buby Rent e **€66.927,54** (`12,2%`, 215 interventi) hanno campo `addebitato_cliente` non compilato.
- **Impatto sulla soddisfazione:** la valutazione media è stabile per tipo di mezzo (`auto 4,11`, `ebike 4,10`, `furgone 4,13`), ma crolla da **`4,16/5`** (5.512 noleggi senza danni) a **`3,46/5`** (453 noleggi con danni segnalati).

### 3.4 Flussi one-way e KPI #8 segnalazioni classificate

- **Matrice one-way (184 noleggi):** da `TOR` partono 60 one-way (19 verso `STR`, 18 verso `ALB`, 14 verso `BAR`, 9 verso `CAS`) ma ne rientrano solo 37 → **deficit netto `-23` veicoli** su Torino Lingotto, assorbito da `STR` (`+11`), `ALB` (`+7`) e `BAR` (`+6`).
- **KPI #8 completo (3.439 segnalazioni cliente classificate, `07_kpi_flotta.ipynb`):**

| Categoria app | Urgenza `alta` | Urgenza `media` | Urgenza `bassa` | Totale | Quota |
| --- | ---: | ---: | ---: | ---: | ---: |
| `danno` | 137 | 225 | 120 | **482** | 14,0% |
| `guasto` | 47 | 57 | 140 | **244** | 7,1% |
| `altro` | 7 | 290 | 2.416 | **2.713** | 78,9% |
| **Totale** | **191** | **572** | **2.676** | **3.439** | **100%** |

Per sede: `TOR` 1.211 (`152` danni, `87` guasti), `ALB` 606 (`85`, `49`), `STR` 597 (`82`, `32`), `BAR` 519 (`86`, `39`), `CAS` 506 (`77`, `37`).

---

## 4. Previsione della domanda e pricing dinamico (Notebook `06`)

### 4.1 Impostazione sperimentale

- **Pannello completo:** `795` righe (`53` settimane complete × `5` sedi × `3` tipi veicolo, `9.999` noleggi effettivi esclusi `1.403` annullati e `121` sulle 2 settimane parziali ai bordi). Media `12,43` noleggi/cella, mediana `11`, `15` zeri (prevalentemente furgoni su `BAR`/`STR`).
- **Feature:** solo informazioni note al momento della previsione — lag settimanali (`lag_1`, `lag_2`, `lag_4`), medie mobili (`ma_4`, `ma_8`), armoniche di calendario (`sin`/`cos` settimana dell'anno), festivi/ponti e one-hot di sede e tipo veicolo.
- **Split temporale stretto (zero leakage):** `train` `615` righe (`2025-12-01` .. `2026-09-07`), `test` `120` righe (`2026-09-14` .. `2026-11-02`, ultime 8 settimane). Valutazione sia a **1 settimana** (`1-step`) sia sul regime operativo reale a **4 settimane ricorsive** (`4w-ricorsivo`, dove i lag futuri usano le predizioni del modello).

### 4.2 Confronto modelli sul test set (ultime 8 settimane)

| Regime | Modello | MAE | RMSE | WAPE (%) | MAPE positivi (%) |
| --- | --- | ---: | ---: | ---: | ---: |
| 1-step (sede × tipo) | Baseline Naive (`lag_1`) | 3,333 | 4,406 | 24,3% | 41,4% |
| 1-step (sede × tipo) | Baseline Media Mobile 4w | 2,650 | 3,609 | 19,3% | 31,4% |
| 1-step (sede × tipo) | Ridge | 2,570 | 3,429 | 18,7% | 30,2% |
| 1-step (sede × tipo) | HGBR Poisson | **2,494** | 3,456 | **18,2%** | **29,1%** |
| 1-step (sede × tipo) | RandomForest | 2,577 | 3,541 | 18,8% | 29,4% |
| **4w-ricorsivo (sede × tipo)** | Baseline Media Mobile 4w | 2,900 | 3,981 | 21,1% | 33,3% |
| **4w-ricorsivo (sede × tipo)** | **Ridge (`ridge_v1`, selezionato)** | **2,708** | **3,631** | **19,7%** | **31,5%** |
| **4w-ricorsivo (sede × tipo)** | HGBR Poisson | 2,806 | 3,909 | 20,5% | 32,9% |
| **4w-ricorsivo (sede × tipo)** | RandomForest | 2,784 | 3,879 | 20,3% | 33,0% |
| **Aggregato sede (4w-ricorsivo)** | Baseline Media Mobile 4w | 5,763 | 7,124 | 14,0% | 18,3% |
| **Aggregato sede (4w-ricorsivo)** | **Ridge (`ridge_v1`)** | **5,123** | **6,588** | **12,5%** | **16,0%** |
| **Aggregato sede (4w-ricorsivo)** | HGBR Poisson | 5,151 | 6,910 | 12,5% | 18,0% |

- **Interpretazione statistica:** su un processo di conteggio con media `13,72` noleggi/sett nel test, il rumore teorico irriducibile di Poisson ha MAE atteso minimo ≈ **`2,96`**; `Ridge` a **`2,708`** (4w-ricorsivo) cattura quindi la quasi totalità della componente prevedibile di livello e stagionalità.
- **Scelta di produzione:** `Ridge` (`ridge_v1`) è il miglior modello nel regime operativo `4w-ricorsivo`, è lineare, interpretabile e stabile su un solo anno di storico (evita l'overfitting dei modelli ad albero su `n=615`).

### 4.3 Previsioni operative (4 settimane: `2026-11-09` – `2026-12-06`) e pricing dinamico

| Sede | Sett. `2026-11-09` | Sett. `2026-11-16` | Sett. `2026-11-23` | Sett. `2026-11-30` | Totale 4 settimane |
| --- | ---: | ---: | ---: | ---: | ---: |
| Torino Lingotto (`TOR`) | 63,9 | 61,7 | 60,6 | 59,3 | **245,5** |
| Alba (`ALB`) | 35,0 | 32,6 | 30,7 | 29,8 | **128,1** |
| Casale Monferrato (`CAS`) | 31,7 | 30,3 | 28,8 | 27,3 | **118,1** |
| Stresa (`STR`) | 30,6 | 30,9 | 28,1 | 26,7 | **116,3** |
| Bardonecchia (`BAR`) | 21,5 | 21,7 | 20,1 | 19,0 | **82,3** |

- **`export_app/previsioni_prezzo.csv` (`ridge_pricing_v1`, 60 righe):** combina la tariffa stagionale media ponderata per flotta di sede (`tariffe.csv`) con un moltiplicatore di domanda limitato a **`[0,85; 1,15]`** (`±15%` rispetto al rapporto domanda prevista / media storica), con confidenza calibrata sul WAPE di gruppo (`[0,55; 0,95]`). Le tariffe per prenotazioni fuori finestra (es. 2027) continuano a usare il listino esatto per modello di `tariffe.csv`.
- **Limite principale:** disponendo di **un solo anno** di storico, non è ancora stimabile una stagionalità anno-su-anno (`lag_52`); le armoniche di calendario approssimano l'andamento stagionale ma andranno ricalibrate dopo il secondo anno operativo.

---

## 5. Elaborazione testi / NLP, RAG e sintesi (Notebook `05`)

### 5.1 Rimozione PII, estrazione targa e split congelato

- **Depurazione PII (`rimuovi_pii`):** rimuove intestazioni di moduli web (`Nome | Email | Tel`), prefissi di telefonate trascritte (`op.` e nominativo), footer client, commiati brevi, firme personali/aziendali, indirizzi email (`[EMAIL]`), telefoni (`[TELEFONO]`) e P.IVA (`[PIVA]`).
  - *Miglioramento emerso dall'audit tecnico:* la verifica delle sintesi brevi ha individuato e corretto un bug sul troncamento delle email di `feedback_positivo` che iniziavano con `"Grazie mille, tutto perfetto..."` (ora il commiato scatta solo su righe brevi `≤ 45` caratteri) e sulle firme aziendali a 5 token (`... Vini & Sapori Srl`). Esito post-fix su tutte le 5.033 comunicazioni: **0 email residue**, **0 intestazioni modulo/telefonata**, **0 firme aziendali residue**.
- **Estrazione `targa_estratta`:** regex multi-formato (targhe `AA123BB`, codici asset `EB-TOR-001`, codici `id_veicolo` risolti su `flotta.csv`) estrae una targa su **2.650 / 5.033** comunicazioni (`1.129 / 3.439` segnalazioni cliente). Sulle 1.129 segnalazioni con targa estratta, **1.122 (`99,38%`)** coincidono esattamente con la targa del veicolo associato; i 7 scostamenti derivano dal collegamento euristico `id_noleggio_corretto` a un noleggio vicino dello stesso cliente (caso in cui la `targa_estratta` dal testo è anzi più affidabile del collegamento automatico!).
- **Split congelato (`dai/modelli/split_comunicazioni.csv`):** 80/20 stratificato (`SEED=42`), **`4.026` train / `1.007` test** (`692` clienti nel test), tutte e **16 le categorie** rappresentate in entrambi gli insiemi (inclusa la classe rara `furto_smarrimento`: 6 train / 1 test).

### 5.2 Confronto sul test set: Baseline TF-IDF+LogReg vs RAG k-NN (`char_wb`) offline

| Modello | Subset (`n`) | Acc. 16 cat. | Macro-F1 16 cat. | Macro-F1 3 cat. app | Acc. urgenza | Macro-F1 urgenza |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Baseline TF-IDF (1–2 gram) + LogReg** | Tutti (`1.007`) | **0,9940** | 0,9911 | **0,9991** | 0,8292 | 0,6683 |
| Baseline TF-IDF (1–2 gram) + LogReg | Solo clienti (`692`) | **0,9913** | 0,9851 | **0,9979** | 0,8772 | 0,6484 |
| **RAG k-NN `char_wb` (3–5, `k=5`, offline)** | Tutti (`1.007`) | 0,9921 | **0,9912** | 0,9903 | **0,8699** | **0,6825** |
| RAG k-NN `char_wb` (3–5, `k=5`, offline) | Solo clienti (`692`) | **0,9913** | **0,9893** | 0,9900 | **0,9162** | **0,6678** |

- **Qualità del retrieval RAG (`char_wb` sul solo `train`):** **Retrieval Recall@5 = `99,50%` (`1.002 / 1.007`)**, similarità coseno media sui top-5 = `0,773`. Anche sulla classe rarissima `furto_smarrimento` (`COM-STR-00585`) i top-3 esempi recuperati sono tutti `furto_smarrimento` (`sim 0,779–0,799`).
- **Breakdown multilingua sul test (`n=1.007`):**
  - `it` (`995`): categoria `99,50%` Baseline vs `99,30%` RAG k-NN; urgenza `82,81%` vs **`86,83%`**.
  - `en` (`11`): categoria `90,91%` entrambi (1 solo errore su `COM-STR-00007`, comunque mappato correttamente a `guasto` nell'app); urgenza `90,91%` Baseline vs **`100,00%`** RAG k-NN.
  - `fr` (`1`): `100,0%` su categoria e urgenza per entrambi.
- **Scelta architetturale e governance RAG + LLM:** la baseline `tfidf_logreg_v1` massimizza la precisione sulle 3 categorie applicative (`0,9991` macro-F1), mentre il **RAG k-NN offline** migliora l'urgenza di **`+4,1` punti percentuali** (`+3,9 p.p.` sui clienti) senza dipendenze esterne. La cella **Few-shot RAG + LLM** (OpenAI-compatibile con cache JSONL, retry/backoff e parser JSON stretto) è già testata con self-check ed è mantenuta disattivata in assenza di `LLM_API_KEY`, in coerenza con `dai/README.md` §5 (*«accesso e costi di un eventuale servizio LLM vanno concordati con il cliente»*). L'attivazione richiede solo di configurare `LLM_API_KEY` (o Ollama locale) e rieseguire `05`: l'export aggiorna automaticamente la colonna `sintesi` con `sintesi_llm`.

### 5.3 Analisi degli errori sul test set (`n = 1.007`)

Tutti e **6 gli errori di categoria** della baseline (`6 / 1.007 = 0,60%`) sono stati ispezionati integralmente:

| ID | Lingua / Canale | Categoria reale | Predetta (app) | Conf. | Testo PII-free | Causa radice |
| --- | --- | --- | --- | ---: | --- | --- |
| `COM-BAR-00255` | `it` / `modulo_web` | `cancellazione` | `feedback_positivo` (`altro`) | 0,375 | `v. foto` | **Allegato senza testo:** impossibile da classificare senza immagine |
| `COM-CAS-00216` | `it` / `modulo_web` | `cancellazione` | `feedback_positivo` (`altro`) | 0,311 | `vedi allegato` | **Allegato senza testo:** impossibile da classificare senza allegato |
| `COM-TOR-00018` | `it` / `telefonata` | `danno_carrozzeria` | `reclamo_addebito` (`altro`) | 0,279 | `vedi allegato` | **Allegato senza testo:** unico errore che cambia la categoria app (`danno`→`altro`) |
| `COM-ALB-00021` | `it` / `whatsapp` | `guasto_elettrico_batteria` | `assistenza_stradale` (`guasto`) | 0,227 | `il display e' nero e non da' assistenza, sono bloccato a Bra` | **Ambiguità semantica:** e-bike ferma in strada; **categoria app `guasto` corretta** |
| `COM-TOR-00668` | `it` / `whatsapp` | `guasto_elettrico_batteria` | `assistenza_stradale` (`guasto`) | 0,176 | `il display e' nero e nn da' assistenza, sono bloccato a Superga` | Stessa ambiguità semantica; **categoria app `guasto` corretta** |
| `COM-STR-00007` | `en` / `telefonata` | `guasto_meccanico` | `assistenza_stradale` (`guasto`) | 0,421 | `Hi, the vehicle (Renault Captur) won't start near Baveno...` | Guasto + richiesta carro attrezzi in inglese; **categoria app `guasto` corretta** |

- **Osservazione operativa chiave:** tutti e 6 gli errori hanno **confidenza molto bassa (`0,176`–`0,421`, contro una mediana di `0,959` su tutto il dataset)**. Una soglia di revisione operatore (`confidence < 0,60`, già supportata dalla coda `GET /analytics/classificazioni/pending` + `PATCH /analytics/classificazioni/{id}/valida`) intercetta il **100% degli errori di categoria** sul test set.
- **Urgenza (`gravita`):** la classe `alta` (`60` casi nel test) ha `recall 53,3%` e `precision 32,0%` nella baseline perché i testi brevi di `danno_carrozzeria` / `guasto` spesso non esplicitano l'entità del fermo (`class_weight="balanced"` sovra-segnala i casi dubbi per non perdere emergenze). Il **RAG k-NN offline** riduce significativamente i falsi positivi portando l'accuracy sull'urgenza a **86,99%** (`91,62%` sui clienti).

### 5.4 Sintesi estrattiva PII-free e popolamento app senza leakage

- Per esportare le **3.439 segnalazioni cliente** (`export_app/segnalazioni.csv` e `classificazioni_segnalazioni.csv`) senza memorizzazione in-sample, `05` usa le predizioni hold-out sul test e predizioni **5-fold out-of-fold** (`StratifiedKFold`, `SEED=42`) sul train.
- La `sintesi` estrattiva deterministica (`sintesi_estrattiva`) ripulisce formule di saluto, usa l'oggetto in caso di corpo vuoto/punteggiatura e integra l'oggetto sui rimandi ad allegato: lunghezza media **83,0 caratteri** (`min 7`, `max 139`), **100% compilata**, **0 PII** e **0 troncamenti anomali** (solo 4 righe < 20 caratteri, tutte oggettivamente brevi: `Annullo noleggio`, `V. foto`, `Vedi allegato`).

---

## 6. Verifica a campione e valutazione umana

Per rigore metodologico distinguiamo nettamente ciò che è **già stato verificato tecnicamente** da ciò che richiede la **valutazione umana del revisore** (`Felipe`, `dai/README.md` §2 e §5).

### 6.1 Audit tecnico già eseguito (17/12/2026)

1. **Pulizia strutturata:** spot-check su 10 categorie di difetti critici (`importo_x10`, `importo_negativo`, `km_fine < km_inizio`, `targa_al_posto_dell_id`, date/anni errati, rating fuori scala, email senza `@`) → **10/10 risolti correttamente** (§ 2.3).
2. **Errori NLP sul test:** ispezione integrale dei **6/1.007** errori di categoria (§ 5.3) → 3 allegati senza testo, 3 sovrapposizioni `guasto`/`assistenza_stradale` tutte corrette a livello app.
3. **Qualità PII e sintesi:** controllo automatico su **5.033** testi PII-free e **3.439** sintesi esportate → **0 email**, **0 telefoni**, **0 intestazioni**, **0 firme aziendali**; risolto il bug di troncamento sulle 37 email di `feedback_positivo` e sul corpo `.` di `COM-BAR-00009`.
4. **Coerenza `targa_estratta`:** **1.122 / 1.129 (`99,38%`)** allineate al veicolo del noleggio; verificati tutti i 7 scostamenti (noleggio vicino associato dall'euristica di `03`).
5. **Import end-to-end nell'app WSA:** esecuzione reale di `import_dai.py` (`includi_analytics=True`) su tutti i 9 CSV (veicoli, tariffe, prenotazioni, manutenzioni, segnalazioni, classificazioni ML, KPI, previsioni domanda, previsioni prezzo) → **0 scarti**, **0 duplicati** su secondo import idempotente, **90/90 test pytest API verdi**.

### 6.2 Campione stratificato pronto per la verifica umana (Felipe)

Il notebook `05` genera in modo riproducibile (`SEED=42`) il file **[`dai/modelli/campione_verifica_umana.csv`](./modelli/campione_verifica_umana.csv)** con **50 comunicazioni** del test set, **senza ground truth** (revisione cieca) e **senza PII**:

- **Copertura garantita:** `16 / 16` categorie reali (inclusa `furto_smarrimento`), `7 / 7` canali (`email` 13, `nota_tecnico` 13, `whatsapp` 9, `modulo_web` 6, `telefonata_trascritta` 4, `nota_operatore` 3, `sms` 2), `3 / 3` urgenze (`bassa` 29, `alta` 13, `media` 8), lingue `it` (44) + `en` (5) + `fr` (1), `26` casi con `targa_estratta`.
- **Strati inclusi:** tutti i **6 errori** della baseline sul test (`errore_baseline_test`), **12** per copertura categorie (`copertura_categoria`), **5** in lingua estera (`lingua_estera`), **6** a bassa confidenza `< 0,70` (`bassa_confidenza`), **6** a urgenza alta (`urgenza_alta`), **7** per copertura canali (`copertura_canale`) e **8** casuali (`campione_casuale_test`).
- **Procedura per Felipe prima della demo del 22/01/2027:**
  1. Aprire `dai/modelli/campione_verifica_umana.csv` (Excel / LibreOffice Calc).
  2. Leggere `oggetto_senza_pii` e `testo_senza_pii` e compilare le 4 colonne `esito_categoria`, `esito_urgenza`, `esito_sintesi`, `esito_targa` con `OK`, `PARZIALE` o `ERRORE` (più eventuali commenti in `note_revisore`).
  3. Riportare i conteggi finali nella tabella di chiusura sottostante.

#### Tabella di sintesi della verifica umana (da completare e firmare)

| Dimensione valutata | Campione (`n`) | `OK` | `PARZIALE` | `ERRORE` | Note del revisore |
| --- | ---: | ---: | ---: | ---: | --- |
| Categoria (`categoria_predetta` / `categoria_app`) | 50 | *da compilare* | *da compilare* | *da compilare* | |
| Urgenza (`urgenza_predetta`) | 50 | *da compilare* | *da compilare* | *da compilare* | |
| Qualità sintesi (`sintesi_prodotta`) | 50 | *da compilare* | *da compilare* | *da compilare* | |
| Estrazione targa (`targa_estratta`) | 50 | *da compilare* | *da compilare* | *da compilare* | |

*Revisore:* Felipe · *Stato:* **In attesa di compilazione su `campione_verifica_umana.csv` (scadenza pre-demo: 22/01/2027).**

---

## 7. Uso responsabile dell'AI e integrazione con WSA

1. **Separazione rigorosa di `_ground_truth/`:** mai letto in pulizia (`01`–`03`) né come feature nei modelli (`05`–`06`); usato solo per le metriche di test.
2. **Nessuna azione automatica da testi liberi:** i messaggi dei clienti sono trattati come input non fidato; la classificazione produce solo etichette di triage e una coda di validazione umana (`GET /analytics/classificazioni/pending`, `PATCH /analytics/classificazioni/{segnalazione_id}/valida`). Nessun rimborso, annullamento o addebito scatta automaticamente dal testo.
3. **Minimizzazione e protezione PII:** `rimuovi_pii` depura i testi prima di qualsiasi vettorizzazione o chiamata API esterna; in database WSA i dati anagrafici (`Cliente.nome`, `Cliente.email`, `Utente.email`) sono cifrati a livello applicativo (`StringaCifrata` + `blind_index`); il flusso inverso WSA → DAI (`app.export_dai`) esporta solo ID pseudonimizzati (`cliente_id`), senza nomi né email.
4. **Trasparenza su costi e servizi LLM esterni:** nessuna chiave API nel repository; l'eventuale adozione di un LLM esterno per sintesi generative resta subordinata all'approvazione di budget, DPA e fornitore da parte del cliente.
5. **Contratto dati unificato:** schema completo, chiavi di idempotenza, endpoint REST ed esempi di risposta JSON verificati dal vivo sono documentati in [`../docs/CONTRATTO-DATI.md`](../docs/CONTRATTO-DATI.md) e [`DIZIONARIO_DATI.md`](./DIZIONARIO_DATI.md).

---

## 8. Raccomandazioni operative per Buby Rent

1. **Ridurre i fermi di carrozzeria (impatto massimo sul margine e sul rating):** `carrozzeria` spiega da sola il **38,9% dei giorni di fermo** (`7,06` gg/intervento) e **€214.939** di costi, e i danni abbattono il rating di `-0,70` stelle. Azioni: check-in/check-out fotografico obbligatorio (già implementato nell'app WSA), SLA con le carrozzerie convenzionate (< 5 gg) e compilazione obbligatoria di `addebitato_cliente` per recuperare la quota oggi non tracciata (€66.927).
2. **Ribilanciamento pianificato della flotta tra sedi:** attivare trasferimenti periodici (o incentivi tariffari one-way di rientro) da **Stresa (`+11`), Alba (`+7`) e Bardonecchia (`+6`) verso Torino Lingotto (`-23`)**, e sfruttare la stagionalità complementare tra Alba (picco ottobre), Stresa (picco agosto) e Bardonecchia (inverno + agosto) per spostare auto stagionalmente.
3. **Ottimizzazione del parco e-bike:** con un utilizzo medio del **`22,5%`** (contro il `58,8%` delle auto), valutare la riduzione del parco e-bike nei mesi invernali o pacchetti turistici/aziendali mirati su Stresa, Alba e Bardonecchia.
4. **Triage assistito delle segnalazioni in dashboard:** instradare in cima alla coda operatore le segnalazioni con `urgenza = alta` (191 casi/anno, quasi tutte `danno` o `guasto`) e mettere in revisione obbligatoria le predizioni con `confidence < 0,60` (che catturano il 100% degli errori sul test, inclusi i messaggi `"vedi allegato"`).
5. **Evoluzione data-driven al 2° anno:** raccogliere un secondo anno continuo tramite `export_dai.py` per introdurre `lag_52` nel modello `ridge_v1`, valutare l'adozione del classificatore **RAG k-NN** (o ensemble Baseline + RAG) sull'urgenza (`+4,1 p.p.`), e decidere con il cliente se abilitare la sintesi generativa RAG + LLM.
