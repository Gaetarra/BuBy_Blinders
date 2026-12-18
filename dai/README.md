# Buby Rent – Team DAI (Data Analyst e AI Specialist)

Progetto Laboratorio Integrato · ITS Academy ICT Piemonte · Caso 3: Trasporti con noleggi

Questa cartella contiene il lavoro del team DAI: dati, pulizia, analisi e componenti di intelligenza artificiale. L'applicazione web è del team WSA (`../buby-rent/`, documentata in `../DOCUMENTAZIONE.md`): i nostri risultati entrano nell'app attraverso il contratto dati.

## 1. Cosa dobbiamo consegnare

Dal documento del progetto (`../Consegna progetto informazioni.md`):

- dataset puliti e **dizionario dei dati**;
- notebook o script documentati;
- endpoint o file di output **nel formato concordato** con WSA (contratto dati);
- almeno una **componente di analisi** (i KPI del caso) e una **componente sui testi** (classificazione, estrazione di informazioni o sintesi); eventuale modello predittivo o componente basata su LLM, con un uso responsabile dell'AI;
- **report dei risultati** e demo finale.

Obiettivi del caso: prevedere la domanda per sede e periodo e migliorare l'utilizzo della flotta; classificare danni e richieste di assistenza e ridurre i tempi di fermo.

Valutazione DAI: correttezza e qualità dei dati, rigore dell'analisi, utilità e affidabilità delle componenti AI. Criteri comuni: qualità del prodotto, collaborazione tra i team, rispetto delle scadenze, chiarezza della documentazione, efficacia della demo.

## 2. Ruoli

Referente del team: **Gabriele**. La gerarchia è aperta: le decisioni si prendono insieme. Il referente tiene i contatti con WSA e con il cliente e manda lo stato settimanale.

Ruoli disponibili: ognuno sceglie quello più adatto a sé e scrive il proprio nome nella colonna «Chi». Un ruolo può avere più persone, e chi ha finito la propria parte aiuta gli altri.

| Ruolo | Di cosa si occupa | Consegne | Chi |
| --- | --- | --- | --- |
| Dati e integrazione | Pipeline di pulizia ed export per l'app, dettagli tecnici del contratto dati con WSA, pseudonimizzazione | Dataset puliti, dizionario dei dati, export per l'app | |
| Analisi e previsione | KPI della flotta (sezione 5) e previsione della domanda per sede e periodo | Notebook dei KPI, modello di previsione, file delle previsioni nel formato concordato | |
| Testi e AI | Classificazione dei messaggi dei clienti (categoria, urgenza, sintesi, targa citata) e sua valutazione | Notebook del classificatore, metriche sul test set, file delle classificazioni nel formato concordato | |
| Verifica a campione | Controlla un campione di righe pulite e di messaggi classificati, confrontandoli con l'originale, e annota gli errori trovati | Tabella delle verifiche, usata nel report come valutazione umana | Felipe |

Report dei risultati: ognuno scrive la sezione della propria parte; il referente la raccoglie in un unico documento.

## 3. Calendario

| Quando | Cosa |
| --- | --- |
| Gio 19/11 | Preparare il SAL 1: formati di scambio (sezione 6) e domande aperte per WSA |
| **Ven 20/11** | **SAL 1**: presentazione di analisi, schema dati e contratto; schema e contratto vengono congelati |
| 23–27/11 | Dizionario dei dati; KPI definiti e calcolati; prime versioni semplici di previsione e classificazione, con dati di test separati |
| 30/11–04/12 | Modello di previsione e classificatore definitivi, valutati; export di previsioni e classificazioni nel formato concordato (ultimo incontro in aula il 4/12) |
| 07–11/12 | Integrazione nell'app con WSA e prova dell'import; bozza del report dei risultati |
| 14–17/12 | Report finale, slide, prova della demo |
| **Ven 22/01/2027** | **Presentazione finale** davanti al cliente (proroga rispetto all'11/01/2027) |

Ogni settimana il referente manda al cliente un breve stato scritto (richiesto dal documento del progetto).

## 4. Dati e pipeline

Dati sintetici: nessuna persona o azienda reale. Periodo: 01/11/2025 – 10/11/2026. Sedi: `TOR` (Torino Lingotto), `ALB` (Alba), `BAR` (Bardonecchia), `STR` (Stresa), `CAS` (Casale Monferrato). Dettagli sui difetti presenti nei dati grezzi in `dati/README_dati_sporchi.md`.

```
files/                          anagrafiche: sedi, flotta (150 veicoli), tariffe
dati/buby_rent_dati_sporchi/    dati grezzi per sede: noleggi, manutenzioni, comunicazioni
dati/buby_rent_dati_sporchi/_ground_truth/   etichette corrette e log dei difetti: SOLO per valutare
dati/Notebooks_Buby_Rent/       notebook della pipeline
dati_puliti/                    output della pulizia (per sede e *_tutti_pulito.csv)
export_app/                     file pronti per l'importatore dell'app WSA
```

I notebook si eseguono dalla loro cartella, in quest'ordine: `01_data_noleggi` → `02_data_manutenzioni` e `03_data_comunicazioni` → `04_export_app`. Dipendenze in `dati/Notebooks_Buby_Rent/requirements.txt` (pandas, numpy).

```bash
cd dati/Notebooks_Buby_Rent
jupyter nbconvert --to notebook --execute --inplace 01_data_noleggi.ipynb
```

Volumi puliti: 11.402 noleggi, 1.865 interventi di manutenzione, 5.033 comunicazioni.

Le comunicazioni pulite sono classificate dal notebook `05_classificatore_comunicazioni.ipynb` (confronto offline tra Baseline TF-IDF + Logistic Regression e RAG k-NN `char_wb`, più cella Few-shot RAG + LLM pronta su `LLM_API_KEY`) e popolate in `export_app/segnalazioni.csv` e `export_app/classificazioni_segnalazioni.csv`. Il collegamento tra messaggi e noleggi (`id_noleggio_corretto`) concorda al 90,09% con il ground truth: alcune richieste di informazioni vengono collegate a un noleggio vicino (possibile raffinamento futuro escludendo le `richiesta_info`).

## 5. Analisi e AI

**KPI** (calcolati in `07_kpi_flotta.ipynb`, esportati in `kpi/` e documentati in `REPORT_RISULTATI.md`):

- tasso di utilizzo della flotta: giorni noleggiati su giorni disponibili, per sede, tipo di veicolo e mese;
- giorni di fermo per manutenzioni e danni, per sede e tipo di intervento;
- costi di manutenzione per veicolo e per km;
- ricavi per sede e mese, ricavo medio per noleggio;
- tasso di annullamento e di no-show (colonna `no_show`);
- noleggi con riconsegna in un'altra sede: flussi tra sedi e sbilanciamento della flotta;
- valutazione media dei clienti;
- segnalazioni per categoria e urgenza (dopo la classificazione).

**Previsione della domanda**: numero di noleggi per sede, settimana e tipo di veicolo. Test sulle ultime settimane del periodo (split temporale), confronto con un modello di riferimento semplice (per esempio la media delle settimane precedenti), metriche MAE e MAPE. Attenzione: c'è un solo anno di dati, quindi la stagionalità annuale non si può stimare confrontando lo stesso periodo di anni diversi; servono caratteristiche di calendario (mese, festivi, fine settimana).

**Classificazione dei messaggi**: i campi da produrre si decidono al SAL 1 (sezione 6). Metodo:

1. divisione in addestramento e test, stratificata per categoria;
2. modello di riferimento semplice (TF-IDF e regressione logistica);
3. LLM a cui si passano come esempi i messaggi più simili presi dall'addestramento (approccio RAG);
4. confronto con accuratezza, F1 macro e matrice di confusione sul test. La sintesi si valuta a campione da una persona.

**Uso responsabile dell'AI**:

- `_ground_truth` serve solo a valutare: mai nella pulizia, mai come feature;
- il testo dei messaggi è un input non fidato: nessuna azione automatica nasce da quello che c'è scritto;
- prima di inviare testi a un servizio esterno si tolgono i dati personali;
- accesso e costi di un eventuale servizio LLM vanno concordati con il cliente.

## 6. Contratto dati con WSA

La specifica completa e unificata del contratto dati (CSV bidirezionali, chiavi di idempotenza, endpoint REST ed esempi JSON verificati) è raccolta in [`../docs/CONTRATTO-DATI.md`](../docs/CONTRATTO-DATI.md); il dizionario completo di tutti i dataset è in [`DIZIONARIO_DATI.md`](./DIZIONARIO_DATI.md).

I notebook `04_export_app`, `05_classificatore_comunicazioni` e `06_previsione_domanda` producono in `export_app/` i file importati da `python -m app.import_dai /dai --analytics`:

| File | Colonne principali | Righe |
| --- | --- | ---: |
| `tariffe.csv` | listino 2025–2027 (30 colonne) | 38 |
| `veicoli.csv` | `sede, citta, tipo, targa, stato, km` | 150 |
| `prenotazioni.csv` | `codice_esterno, email_cliente, nome_cliente, targa, inizio, fine, stato` | 11.306 |
| `manutenzioni.csv` | `codice_esterno, targa, codice_veicolo, codice_prenotazione_origine, tipo_intervento, officina, descrizione, stato, inizio, fine, km_veicolo, costo_eur, addebitato_cliente` | 1.864 |
| `segnalazioni.csv` | `codice_esterno, codice_prenotazione, canale, email_mittente, oggetto, testo, ricevuta_il, targa, categoria, urgenza, sintesi, targa_estratta` | 3.439 |
| `classificazioni_segnalazioni.csv` | `codice_esterno, categoria, categoria_dettagliata, urgenza, confidence, modello, sintesi, targa_estratta` | 3.439 |
| `previsioni_prezzo.csv` | `sede, id_sede, veicolo_tipo, data_inizio, data_fine, prezzo_giornaliero, prezzo_settimanale, confidence, modello` (+ feature) | 60 |

Più `kpi/kpi_sede_mese.csv` (65 righe) e `modelli/previsioni.csv` (60 righe), tutti verificati con `import_dai` con **0 scarti**.

- **Valori**: `tipo` usa i valori dell'app (`auto`, `furgone`, `ebike`), e `stato` delle prenotazioni gli stati dell'app (`conclusa`, `annullata`, `in_corso`).
- **No-show e targhe**: i no-show diventano `annullata`. Le e-bike usano il codice asset come targa.
- **Righe non esportate**: 88 noleggi con email del cliente non recuperabile e 4 con veicolo sconosciuto.
- **Segnalazioni**: `segnalazioni.csv` è compilato su tutte le 3.439 righe dal notebook `05` (`categoria`, `urgenza`, `sintesi` PII-free e `targa_estratta`) e importato automaticamente da `import_dai.py` insieme a `classificazioni_segnalazioni.csv`.

**Decisioni consolidate dopo il SAL 1** (tutte formalizzate in `../docs/CONTRATTO-DATI.md`):

1. **Campi segnalazione e mappatura categorie:** `segnalazioni.csv` e `classificazioni_segnalazioni.csv` esportano `categoria` app (`danno`, `guasto`, `assistenza`), `categoria_dettagliata` (16 classi), `urgenza`, `confidence`, `sintesi` PII-free e `targa_estratta`; la tabella di corrispondenza 16 → 3 è documentata in `docs/CONTRATTO-DATI.md`.
2. **Perimetro segnalazioni:** le 3.439 comunicazioni clienti sono importate in `segnalazioni` + `classificazioni_segnalazione` (visibili in `/dashboard` con ricerca `?q=` e validazione ML); le comunicazioni interne operative sono gestite separatamente in `comunicazioni_interne` (cifrate).
3. **Sedi confermate:** le 5 sedi DAI (`TOR` Torino Lingotto, `ALB` Alba, `BAR` Bardonecchia, `STR` Stresa, `CAS` Casale Monferrato) sono allineate tra CSV, seed, test e frontend.
4. **Endpoint KPI e previsioni:** implementati e documentati sotto `/analytics/kpi-dai/*`, `/analytics/previsioni-domanda`, `/analytics/previsioni/*` e `/analytics/classificazioni/*` (71 operazioni OpenAPI complessive).
5. **Pseudonimizzazione inversa WSA → DAI:** implementata in `buby-rent/api/app/export_dai.py` (`cliente_id` al posto di nome/email) e scrubber PII a 0 residui nel notebook `05`.

## 7. Regole di lavoro

- Lavoriamo solo in `dai/`. I file del team WSA (`../buby-rent/`, `../DOCUMENTAZIONE.md`, `../AGENTS.md`, `../docs/`, `../.github/`) non si modificano: se serve una modifica all'app, la si propone a WSA.
- Un branch per argomento (`dai/<argomento>`) e una pull request verso `main`, rivista da un altro membro DAI.
- Dopo ogni modifica a un notebook si rieseguono quelli che seguono, e si committano insieme notebook e CSV prodotti.
- Le metriche si calcolano solo su dati di test separati.
- Niente chiavi API o file `.env` nel repository.
- Quello che produce un assistente AI si controlla sempre prima del commit.

## 8. Stato

**Fatto**

- Dataset sintetico e pipeline di pulizia (notebook `01`–`03`)
- Export completo per l'app WSA (notebook `04`: veicoli, prenotazioni, manutenzioni, segnalazioni)
- Classificatore comunicazioni (`05`): confronto offline Baseline TF-IDF+LogReg (99,4% acc. 16 cat., 0,9991 macro-F1 3 cat. app) vs RAG k-NN `char_wb` (Recall@5 99,5%, urgenza 87,0% / 91,6% clienti) + sintesi estrattiva PII-free su tutte le 3.439 segnalazioni (`segnalazioni.csv` + `classificazioni_segnalazioni.csv`) + artefatto portabile `modelli/classificatore_v1.json.gz` per inferenza live nell'app WSA; cella Few-shot RAG + LLM pronta su `LLM_API_KEY` (scelta di governance/costi, §5)
- Previsione domanda (`06`: `ridge_v1`, WAPE sede 12,5%) + `previsioni_prezzo.csv` (`ridge_pricing_v1`)
- KPI aziendali e analisi flotta (`07`: `kpi_sede_mese.csv`, `kpi_riepilogo_sedi.csv`, `kpi_manutenzioni_tipo.csv` + KPI #8 completo su 3.439 segnalazioni)
- Dizionario dei dati (`DIZIONARIO_DATI.md`), contratto dati unificato (`../docs/CONTRATTO-DATI.md`) e **Report dei risultati** (`REPORT_RISULTATI.md`)
- Campione stratificato cieco (`modelli/campione_verifica_umana.csv`, 50 casi, 16/16 categorie) pronto per la revisione di Felipe
- Export pseudonimizzato inverso WSA → DAI (`buby-rent/api/app/export_dai.py`)

**Da fare**

- [ ] Compilazione e firma della verifica umana a campione su `modelli/campione_verifica_umana.csv` (Felipe) e aggiornamento tabella finale in `REPORT_RISULTATI.md`
- [ ] Eventuale run RAG + LLM su `05_classificatore_comunicazioni.ipynb` solo previa approvazione cliente / fornitura `LLM_API_KEY`
- [ ] Slide finali e prova generale della demo (22/01/2027)
