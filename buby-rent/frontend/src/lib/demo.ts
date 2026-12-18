import type { ComunicazioneInterna, DashboardFlotta, FermoVeicolo, KpiRiepilogoSede, Manutenzione, SegnalazioneDashboard, Trasferimento, Utente, Veicolo } from "./api";

export const SEDI: Record<number, string> = {
  1: "Torino Lingotto",
  2: "Alba",
  3: "Bardonecchia",
  4: "Stresa",
  5: "Casale Monferrato",
};

export const demoUser: Utente = { id: 1, email: "direzione@bubyrent.it", ruolo: "ceo", cliente_id: null, sede_id: null };

const veicoli: Veicolo[] = [
  { id: 1, sede_id: 1, tipo: "auto", targa: "AB123CD", stato: "noleggiato", km: 15000 },
  { id: 2, sede_id: 4, tipo: "ebike", targa: "EB001XX", stato: "danneggiato", km: 300 },
  { id: 3, sede_id: 2, tipo: "auto", targa: "MT777ZZ", stato: "disponibile", km: 100 },
  { id: 4, sede_id: 1, tipo: "furgone", targa: "FG452LM", stato: "in_manutenzione", km: 84210 },
  { id: 5, sede_id: 3, tipo: "auto", targa: "GH908PQ", stato: "disponibile", km: 22340 },
  { id: 6, sede_id: 5, tipo: "auto", targa: "GK115RT", stato: "prenotato", km: 9120 },
  { id: 7, sede_id: 1, tipo: "ebike", targa: "EB014TO", stato: "disponibile", km: 1240 },
  { id: 8, sede_id: 3, tipo: "furgone", targa: "FM330MI", stato: "noleggiato", km: 51200 },
  { id: 9, sede_id: 4, tipo: "auto", targa: "LS771ST", stato: "in_trasferimento", km: 30410 },
  { id: 10, sede_id: 1, tipo: "auto", targa: "TO562AA", stato: "noleggiato", km: 41870 },
  { id: 11, sede_id: 5, tipo: "ebike", targa: "EB022MI", stato: "disponibile", km: 860 },
  { id: 12, sede_id: 2, tipo: "auto", targa: "TO204TO", stato: "prenotato", km: 6400 },
];

const per: Record<string, number> = {};
veicoli.forEach((v) => (per[v.stato] = (per[v.stato] ?? 0) + 1));

export const demoFlotta: DashboardFlotta = {
  sede_id: null,
  veicoli_totali: veicoli.length,
  veicoli_per_stato: per,
  veicoli,
  prenotazioni: [
    { id: 101, veicolo_id: 1, cliente_id: 12, inizio: "2026-11-18T09:00:00", fine: "2026-11-21T18:00:00", stato: "in_corso" },
    { id: 102, veicolo_id: 6, cliente_id: 14, inizio: "2026-11-20T08:30:00", fine: "2026-11-22T19:00:00", stato: "confermata" },
    { id: 103, veicolo_id: 8, cliente_id: 21, inizio: "2026-11-17T10:00:00", fine: "2026-11-24T10:00:00", stato: "in_corso" },
    { id: 104, veicolo_id: 12, cliente_id: 9, inizio: "2026-11-21T09:00:00", fine: "2026-11-21T20:00:00", stato: "richiesta" },
    { id: 105, veicolo_id: 10, cliente_id: 33, inizio: "2026-11-15T09:00:00", fine: "2026-11-20T09:00:00", stato: "in_corso" },
    { id: 106, veicolo_id: 3, cliente_id: 12, inizio: "2026-11-10T09:00:00", fine: "2026-11-12T18:00:00", stato: "conclusa" },
    { id: 107, veicolo_id: 5, cliente_id: 40, inizio: "2026-11-25T09:00:00", fine: "2026-11-27T18:00:00", stato: "confermata" },
  ],
};

export const demoFermi: FermoVeicolo[] = [
  { veicolo: veicoli[1]!, priorita: 1, giorni_fermo: 8, motivo: "E-bike non si accende dopo la ricarica" },
  { veicolo: veicoli[3]!, priorita: 2, giorni_fermo: 5, motivo: "Tagliando programmato e sostituzione freni" },
  { veicolo: veicoli[8]!, priorita: 3, giorni_fermo: 2, motivo: "Trasferimento Stresa → Torino Lingotto" },
];

export const demoManutenzioni: Manutenzione[] = [
  { id: 1, veicolo_id: 4, veicolo: veicoli[3]!, descrizione: "Tagliando programmato e sostituzione freni", stato: "in_corso", inizio: "2026-11-16T08:30:00", fine: null },
  { id: 2, veicolo_id: 2, veicolo: veicoli[1]!, descrizione: "Controllo batteria e caricabatterie e-bike", stato: "programmata", inizio: "2026-11-22T09:00:00", fine: "2026-11-23T18:00:00" },
];

export const demoTrasferimenti: Trasferimento[] = [
  { id: 1, veicolo_id: 9, veicolo: veicoli[8]!, sede_origine_id: 4, sede_destinazione_id: 1, inizio: "2026-11-19T10:00:00", fine: null, stato: "in_corso", note: "Ribilanciamento weekend" },
];

export const demoSegnalazioni: SegnalazioneDashboard[] = [
  {
    id: 1,
    veicolo_id: 2,
    veicolo: veicoli[1]!,
    cliente_id: 12,
    categoria: "guasto",
    oggetto: "Batteria e-bike",
    canale: "whatsapp",
    testo: "Il display è nero e la batteria non fornisce assistenza dopo 10 km.",
    creato_il: "2026-11-18T11:20:00",
    foto_ids: [],
    classificazione: {
      id: 1,
      segnalazione_id: 1,
      categoria_prevista: "guasto",
      urgenza_prevista: "alta",
      confidence_score: 0.42,
      modello_utilizzato: "tfidf_logreg_v1",
      features_estratte: { categoria_dettagliata: "guasto_elettrico_batteria", sintesi: "Display nero e batteria senza assistenza." },
      creato_il: "2026-11-18T11:21:00",
      validato_da: null,
      validato_il: null,
      categoria_reale: null,
    },
  },
  {
    id: 2,
    veicolo_id: 1,
    veicolo: veicoli[0]!,
    cliente_id: 14,
    categoria: "danno",
    oggetto: "Graffio paraurti",
    canale: "email",
    testo: "Rilevato graffio sul paraurti anteriore durante il parcheggio.",
    creato_il: "2026-11-17T16:40:00",
    foto_ids: [],
    classificazione: {
      id: 2,
      segnalazione_id: 2,
      categoria_prevista: "danno",
      urgenza_prevista: "media",
      confidence_score: 0.94,
      modello_utilizzato: "tfidf_logreg_v1",
      features_estratte: { categoria_dettagliata: "danno_carrozzeria", sintesi: "Graffio sul paraurti anteriore." },
      creato_il: "2026-11-17T16:41:00",
      validato_da: 2,
      validato_il: "2026-11-17T17:10:00",
      categoria_reale: "danno",
    },
  },
];

export const demoComunicazioni: ComunicazioneInterna[] = [
  {
    id: 1,
    sede_id: 1,
    veicolo_id: 4,
    testo: "Verificare consegna pastiglie freni con l'officina entro domani mattina.",
    stato: "aperta",
    creato_da_id: 2,
    assegnato_a_id: null,
    creato_il: "2026-11-19T08:45:00",
  },
  {
    id: 2,
    sede_id: null,
    veicolo_id: null,
    testo: "Ribilanciare almeno 2 utilitarie verso Torino Lingotto prima del weekend.",
    stato: "presa_in_carico",
    creato_da_id: 1,
    assegnato_a_id: 2,
    creato_il: "2026-11-18T15:10:00",
  },
];

/** KPI mensili per sede (valori demo coerenti con demoFlotta/demoFermi). */
export const demoKpiRiepilogo: KpiRiepilogoSede[] = [
  { sede_id: 1, sede_nome: "Torino Lingotto", mese: "2026-11", n_veicoli: 24, noleggi_effettivi: 148, ricavi_eur: 41250, giorni_fermo: 22, tasso_utilizzo: 78.0, tasso_annullamento: 6.0, valutazione_media: 4.6 },
  { sede_id: 2, sede_nome: "Alba", mese: "2026-11", n_veicoli: 16, noleggi_effettivi: 96, ricavi_eur: 26800, giorni_fermo: 11, tasso_utilizzo: 71.0, tasso_annullamento: 5.0, valutazione_media: 4.5 },
  { sede_id: 3, sede_nome: "Bardonecchia", mese: "2026-11", n_veicoli: 12, noleggi_effettivi: 74, ricavi_eur: 21400, giorni_fermo: 9, tasso_utilizzo: 66.0, tasso_annullamento: 7.0, valutazione_media: 4.4 },
  { sede_id: 4, sede_nome: "Stresa", mese: "2026-11", n_veicoli: 10, noleggi_effettivi: 63, ricavi_eur: 18900, giorni_fermo: 7, tasso_utilizzo: 62.0, tasso_annullamento: 4.0, valutazione_media: 4.7 },
  { sede_id: 5, sede_nome: "Casale Monferrato", mese: "2026-11", n_veicoli: 8, noleggi_effettivi: 41, ricavi_eur: 11300, giorni_fermo: 5, tasso_utilizzo: 58.0, tasso_annullamento: 8.0, valutazione_media: 4.3 },
];

/** Weekly demand per site (demo forecast for the 5 DAI sites). */
export const demoDomanda = [
  { giorno: "Lun", torino: 14, alba: 8, bardonecchia: 6, stresa: 5, casale: 7 },
  { giorno: "Mar", torino: 12, alba: 7, bardonecchia: 5, stresa: 4, casale: 6 },
  { giorno: "Mer", torino: 15, alba: 9, bardonecchia: 7, stresa: 6, casale: 8 },
  { giorno: "Gio", torino: 17, alba: 10, bardonecchia: 8, stresa: 7, casale: 9 },
  { giorno: "Ven", torino: 21, alba: 14, bardonecchia: 12, stresa: 11, casale: 13 },
  { giorno: "Sab", torino: 19, alba: 15, bardonecchia: 16, stresa: 14, casale: 12 },
  { giorno: "Dom", torino: 11, alba: 10, bardonecchia: 13, stresa: 12, casale: 8 },
];
