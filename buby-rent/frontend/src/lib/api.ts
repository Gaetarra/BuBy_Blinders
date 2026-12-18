// Client for the Buby Rent FastAPI backend (JWT bearer auth).
export const API_URL = (import.meta.env["VITE_API_URL"] as string | undefined)?.trim() || "http://localhost:8000";

export type Veicolo = {
  id: number;
  sede_id: number;
  tipo: string;
  targa: string;
  stato: string;
  km: number;
  codice_veicolo?: string | null;
  marca?: string | null;
  modello?: string | null;
  tipologia?: string | null;
  alimentazione?: string | null;
  posti?: number | null;
  anno_immatricolazione?: number | null;
};
export type Prenotazione = {
  id: number;
  veicolo_id: number;
  cliente_id: number;
  inizio: string;
  fine: string;
  stato: string;
  assistenza_stradale?: boolean;
  km_illimitati?: boolean;
};
export type Utente = { id: number; email: string; ruolo: string; cliente_id: number | null; sede_id: number | null; mfa_attiva?: boolean };
export type DashboardFlotta = {
  sede_id: number | null;
  veicoli_totali: number;
  veicoli_per_stato: Record<string, number>;
  veicoli: Veicolo[];
  prenotazioni: Prenotazione[];
};
export type FermoVeicolo = { veicolo: Veicolo; priorita: number; giorni_fermo: number; motivo: string };
export type Manutenzione = {
  id: number;
  veicolo_id: number;
  veicolo?: Veicolo | null;
  descrizione: string;
  stato: string;
  inizio: string | null;
  fine: string | null;
};
export type ManutenzioneIn = {
  descrizione: string;
  stato?: string;
  inizio?: string | null;
  fine?: string | null;
};
export type Trasferimento = {
  id: number;
  veicolo_id: number;
  veicolo?: Veicolo | null;
  sede_origine_id: number;
  sede_destinazione_id: number;
  inizio: string | null;
  fine: string | null;
  stato: string;
  note: string | null;
};
export type TrasferimentoIn = {
  sede_destinazione_id: number;
  stato?: string;
  inizio?: string | null;
  fine?: string | null;
  note?: string | null;
};
export type Sede = { id: number; nome: string; citta: string };

// --- Client-facing types ---
export type VeicoloDisponibile = Veicolo & {
  prezzo_giornaliero?: number;
  prezzo_settimanale?: number;
  sconto?: boolean;
  supplemento_km_illimitati_giorno_eur?: number | null;
  assistenza_stradale_giorno_eur?: number | null;
  foto_tipologia_url?: string | null;
};
export type PrenotazioneIn = {
  veicolo_id: number;
  inizio: string;
  fine: string;
  assistenza_stradale: boolean;
  km_illimitati: boolean;
};
export type PrenotazioneOut = Prenotazione & { veicolo?: Veicolo; prezzo_totale?: number };
export type FotoOut = {
  id: number;
  nome_file: string;
  nome_originale: string;
  mime_type: string;
  dimensione: number;
  url: string;
};
export type SegnalazioneIn = { veicolo_id: number; categoria: string; testo: string; foto_ids?: number[] };
export type SegnalazioneOut = { id: number; veicolo_id: number | null; cliente_id: number | null; categoria: string; testo: string; creato_il: string | null; foto_ids?: number[] };
export type ClassificazioneSegnalazione = {
  id: number;
  segnalazione_id: number;
  categoria_prevista: string;
  urgenza_prevista: string;
  confidence_score: number;
  modello_utilizzato: string;
  features_estratte?: Record<string, unknown> | null;
  creato_il: string;
  validato_da: number | null;
  validato_il: string | null;
  categoria_reale: string | null;
};
export type SegnalazioneDashboard = SegnalazioneOut & {
  veicolo?: Veicolo | null;
  oggetto?: string | null;
  canale?: string | null;
  classificazione?: ClassificazioneSegnalazione | null;
};
export type ComunicazioneInterna = {
  id: number;
  sede_id: number | null;
  veicolo_id: number | null;
  testo: string;
  stato: string;
  creato_da_id: number;
  assegnato_a_id: number | null;
  creato_il: string | null;
};
export type ComunicazioneInternaIn = {
  testo: string;
  sede_id?: number | null;
  veicolo_id?: number | null;
  assegnato_a_id?: number | null;
};
export type Operatore = { id: number; email: string; sede_id: number | null };
export type ClienteDati = { id: number; tipo: string; nome: string; email: string };
export type EsportazioneDati = { utente: Utente; privacy_versione: string | null; privacy_accettata_il: string | null; cliente: ClienteDati | null; prenotazioni: PrenotazioneOut[] };
export type PrevisionePrezzo = { id: number; sede_id: number; veicolo_tipo: string; data_inizio: string; data_fine: string; prezzo_giornaliero_previsto: number; prezzo_settimanale_previsto: number; confidence_score: number; modello_utilizzato: string; features_input: string | null; creato_il: string; aggiornato_il: string };

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function request<T>(path: string, token: string | null, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new ApiError(0, `Server non raggiungibile (${API_URL})`);
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const msg = typeof body.detail === "string" ? body.detail : res.status === 401 ? "Credenziali non valide" : `Errore ${res.status}`;
    throw new ApiError(res.status, msg);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export type LoginResponse = {
  access_token?: string;
  refresh_token?: string;
  /** Presente quando l'utente ha il MFA attivo: serve il secondo fattore. */
  mfa_required?: boolean;
  challenge?: string;
};

/** OAuth2 password flow completo (gestisce anche il passo MFA). */
export async function loginRaw(email: string, password: string): Promise<LoginResponse> {
  const form = new URLSearchParams({ username: email, password });
  return request<LoginResponse>("/auth/login", null, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: form,
  });
}

/** OAuth2 password flow: returns a JWT access token. */
export async function loginApi(email: string, password: string): Promise<string> {
  const data = await loginRaw(email, password);
  if (data.mfa_required || !data.access_token) {
    throw new ApiError(428, "MFA richiesto: usa il flusso a due fattori");
  }
  return data.access_token;
}

/** Secondo fattore MFA: challenge del login + codice TOTP o recovery. */
export const loginMfa = (challenge: string, code: string) =>
  request<{ access_token: string; refresh_token: string }>("/auth/login/mfa", null, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ challenge, code }),
  });

export type MfaSetup = { secret: string; otpauth_uri: string };
export const mfaSetup = (t: string) => request<MfaSetup>("/auth/mfa/setup", t, { method: "POST" });
export const mfaEnable = (t: string, code: string) =>
  request<{ recovery_codes: string[] }>("/auth/mfa/enable", t, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code }),
  });
export const mfaDisable = (t: string, password: string) =>
  request<void>("/auth/mfa/disable", t, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });

/** Register a new client. */
export async function registerApi(nome: string, email: string, password: string, tipo: string = "privato"): Promise<Utente> {
  const data = await request<Utente>("/auth/register", null, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nome, email, password, tipo, accetta_privacy: true }),
  });
  return data;
}

export const getMe = (t: string) => request<Utente>("/auth/me", t);
export const patchMe = (t: string, nome: string) => request<ClienteDati>("/auth/me", t, {
  method: "PATCH",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ nome }),
});
export const getMyData = (t: string) => request<EsportazioneDati>("/auth/me/dati", t);
export const deleteMe = (t: string) => request<void>("/auth/me", t, { method: "DELETE" });

export const getSedi = (t: string) => request<Sede[]>("/dashboard/sedi", t);

async function sedeDashboard(t: string): Promise<number | undefined> {
  const utente = await getMe(t);
  if (utente.ruolo !== "admin") return undefined;
  const sedi = await getSedi(t);
  return sedi[0]?.id;
}

export async function getDashboardFlotta(t: string, sedeIdParam?: number | null): Promise<DashboardFlotta> {
  const sedeId = sedeIdParam !== undefined ? (sedeIdParam ?? undefined) : await sedeDashboard(t);
  return request<DashboardFlotta>(
    sedeId === undefined ? "/dashboard/flotta" : `/dashboard/flotta?sede_id=${sedeId}`,
    t,
  );
}

export async function getFermi(t: string, sedeIdParam?: number | null): Promise<FermoVeicolo[]> {
  const sedeId = sedeIdParam !== undefined ? (sedeIdParam ?? undefined) : await sedeDashboard(t);
  return request<FermoVeicolo[]>(
    sedeId === undefined ? "/dashboard/fermi" : `/dashboard/fermi?sede_id=${sedeId}`,
    t,
  );
}

export const setStatoVeicolo = (t: string, id: number, stato: string) =>
  request<Veicolo>(`/veicoli/${id}/stato`, t, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ stato }),
  });

export const rientroServizioVeicolo = (t: string, id: number) =>
  request<Veicolo>(`/veicoli/${id}/rientro-servizio`, t, { method: "POST" });

export async function getDashboardPrenotazioni(
  t: string,
  sedeIdParam?: number | null,
  stato?: string | null,
  limit = 50,
): Promise<PrenotazioneOut[]> {
  const sedeId = sedeIdParam !== undefined ? (sedeIdParam ?? undefined) : await sedeDashboard(t);
  const qs = new URLSearchParams({ limit: String(limit) });
  if (sedeId !== undefined) qs.set("sede_id", String(sedeId));
  if (stato) qs.set("stato", stato);
  return request<PrenotazioneOut[]>(`/dashboard/prenotazioni?${qs.toString()}`, t);
}

export async function getDashboardManutenzioni(
  t: string,
  sedeIdParam?: number | null,
  stato?: string | null,
): Promise<Manutenzione[]> {
  const sedeId = sedeIdParam !== undefined ? (sedeIdParam ?? undefined) : await sedeDashboard(t);
  const qs = new URLSearchParams();
  if (sedeId !== undefined) qs.set("sede_id", String(sedeId));
  if (stato) qs.set("stato", stato);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return request<Manutenzione[]>(`/dashboard/manutenzioni${suffix}`, t);
}

export const createManutenzione = (t: string, veicoloId: number, dati: ManutenzioneIn) =>
  request<Manutenzione>(`/veicoli/${veicoloId}/manutenzioni`, t, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dati),
  });

export async function getDashboardTrasferimenti(
  t: string,
  sedeIdParam?: number | null,
  stato?: string | null,
): Promise<Trasferimento[]> {
  const sedeId = sedeIdParam !== undefined ? (sedeIdParam ?? undefined) : await sedeDashboard(t);
  const qs = new URLSearchParams();
  if (sedeId !== undefined) qs.set("sede_id", String(sedeId));
  if (stato) qs.set("stato", stato);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return request<Trasferimento[]>(`/dashboard/trasferimenti${suffix}`, t);
}

export const createTrasferimento = (t: string, veicoloId: number, dati: TrasferimentoIn) =>
  request<Trasferimento>(`/veicoli/${veicoloId}/trasferimenti`, t, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dati),
  });

export const aggiornaStatoTrasferimento = (t: string, trasferimentoId: number, stato: string) =>
  request<Trasferimento>(`/trasferimenti/${trasferimentoId}/stato?stato=${encodeURIComponent(stato)}`, t, {
    method: "PATCH",
  });

export async function getDashboardSegnalazioni(
  t: string,
  sedeIdParam?: number | null,
  params?: {
    q?: string | undefined;
    categoria?: string | undefined;
    soloPending?: boolean | undefined;
    limit?: number | undefined;
  },
): Promise<SegnalazioneDashboard[]> {
  const sedeId = sedeIdParam !== undefined ? (sedeIdParam ?? undefined) : await sedeDashboard(t);
  const qs = new URLSearchParams({ limit: String(params?.limit ?? 50) });
  if (sedeId !== undefined) qs.set("sede_id", String(sedeId));
  if (params?.q?.trim()) qs.set("q", params.q.trim());
  if (params?.categoria) qs.set("categoria", params.categoria);
  if (params?.soloPending) qs.set("solo_pending", "true");
  return request<SegnalazioneDashboard[]>(`/dashboard/segnalazioni?${qs.toString()}`, t);
}

export const validaClassificazione = (
  t: string,
  segnalazioneId: number,
  dati: { categoria_reale: string; urgenza_reale?: string | null },
) =>
  request<ClassificazioneSegnalazione>(`/analytics/classificazioni/${segnalazioneId}/valida`, t, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dati),
  });

export const getOperatori = (t: string) => request<Operatore[]>("/dashboard/operatori", t);

export const getDashboardComunicazioni = (t: string) =>
  request<ComunicazioneInterna[]>("/dashboard/comunicazioni", t);

export const createComunicazioneInterna = (t: string, dati: ComunicazioneInternaIn) =>
  request<ComunicazioneInterna>("/dashboard/comunicazioni", t, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dati),
  });

export const assegnaComunicazioneInterna = (
  t: string,
  comunicazioneId: number,
  assegnatoAId: number | null,
) => {
  const qs = assegnatoAId != null ? `?assegnato_a_id=${assegnatoAId}` : "";
  return request<ComunicazioneInterna>(`/dashboard/comunicazioni/${comunicazioneId}/assegnazione${qs}`, t, {
    method: "PATCH",
  });
};

// --- Client-facing API ---
export const getVeicoliDisponibili = (
  t: string,
  params: { sede_id: number; da: string; a: string; tipo?: string },
  signal?: AbortSignal,
) => request<VeicoloDisponibile[]>(
  `/veicoli/disponibili?sede_id=${params.sede_id}&da=${encodeURIComponent(params.da)}&a=${encodeURIComponent(params.a)}${params.tipo ? `&tipo=${params.tipo}` : ""}`,
  t,
  signal ? { signal } : {},
);

export const createPrenotazione = (
  t: string,
  data: PrenotazioneIn
) => request<PrenotazioneOut>("/prenotazioni", t, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(data),
});

export const getMyPrenotazioni = (t: string) => request<PrenotazioneOut[]>("/prenotazioni", t);

// --- Ispezioni di check-in/check-out (backlog §9.5) ---
export type IspezioneIn = {
  km?: number | null;
  carburante?: number | null;
  batteria?: number | null;
  foto_id?: number | null;
  note?: string | null;
  danni_rilevati?: boolean;
};
export type IspezioneOut = {
  id: number;
  prenotazione_id: number;
  fase: string;
  km: number | null;
  carburante: number | null;
  batteria: number | null;
  foto_id: number | null;
  note: string | null;
  creato_il: string;
};
export const checkinPrenotazione = (t: string, id: number, dati: IspezioneIn) =>
  request<PrenotazioneOut>(`/prenotazioni/${id}/checkin`, t, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dati),
  });
export const checkoutPrenotazione = (t: string, id: number, dati: IspezioneIn) =>
  request<PrenotazioneOut>(`/prenotazioni/${id}/checkout`, t, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dati),
  });
export const getIspezioni = (t: string, id: number) =>
  request<IspezioneOut[]>(`/prenotazioni/${id}/ispezioni`, t);

export const annullaPrenotazione = (t: string, id: number) =>
  request<PrenotazioneOut>(`/prenotazioni/${id}/annulla`, t, { method: "POST" });

export const prorogaPrenotazione = (t: string, id: number, nuovaFine: string) =>
  request<PrenotazioneOut>(`/prenotazioni/${id}/proroga`, t, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nuova_fine: nuovaFine }),
  });

export const createSegnalazione = (
  t: string,
  data: SegnalazioneIn
) => request<SegnalazioneOut>(`/veicoli/${data.veicolo_id}/segnalazioni`, t, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ categoria: data.categoria, testo: data.testo, foto_ids: data.foto_ids ?? [] }),
});

/** Carica una foto (max 5 MB, JPG/PNG/WebP) e restituisce i metadati. */
export const uploadFoto = (t: string, file: File) => {
  const form = new FormData();
  form.append("file", file);
  return request<FotoOut>("/foto", t, { method: "POST", body: form });
};

/** Storico delle segnalazioni del cliente autenticato. */
export const getMieSegnalazioni = (t: string) => request<SegnalazioneOut[]>("/clienti/segnalazioni", t);

export const getPrevisioneMigliorPrezzo = (
  t: string,
  params: { sede_id: number; veicolo_tipo: string; data_inizio: string; data_fine: string },
  signal?: AbortSignal,
) => request<PrevisionePrezzo | null>(
  `/analytics/previsioni/miglior-prezzo?sede_id=${params.sede_id}&veicolo_tipo=${params.veicolo_tipo}&data_inizio=${encodeURIComponent(params.data_inizio)}&data_fine=${encodeURIComponent(params.data_fine)}`,
  t,
  signal ? { signal } : {},
);

// --- Analytics DAI: KPI mensili e previsioni domanda (dashboard CEO/Operatore) ---
export type KpiSedeMese = {
  id: number; sede_id: number; sede_codice: string; sede_nome: string; mese: string;
  n_veicoli: number; noleggi_totali: number; noleggi_effettivi: number;
  ricavi_eur: number; ricavo_medio_eur: number;
  giorni_noleggiati: number; giorni_flotta: number; giorni_fermo: number;
  tasso_utilizzo: number; tasso_utilizzo_netto: number;
  tasso_annullamento: number; tasso_no_show: number;
  interventi_manutenzione: number; costo_manutenzione_eur: number;
  valutazione_media: number; importato_il: string;
};
export type PrevisioneDomanda = {
  id: number; sede_id: number; sede_nome: string; tipo_veicolo: string;
  settimana_inizio: string; noleggi_previsti: number; modello_versione: string; importato_il: string;
};
export type KpiRiepilogoSede = {
  sede_id: number; sede_nome: string; mese: string | null; n_veicoli: number;
  noleggi_effettivi: number; ricavi_eur: number; tasso_utilizzo: number;
  giorni_fermo: number; tasso_annullamento: number; valutazione_media: number;
};

export const getKpiDaiSede = (t: string, sedeId: number, limit = 24) =>
  request<KpiSedeMese[]>(`/analytics/kpi-dai/sede/${sedeId}?limit=${limit}`, t);

export const getKpiDaiRiepilogo = (t: string) =>
  request<KpiRiepilogoSede[]>("/analytics/kpi-dai/riepilogo", t);

export const getPrevisioniDomanda = (t: string, sedeId?: number | null, settimane = 8) =>
  request<PrevisioneDomanda[]>(
    sedeId == null
      ? `/analytics/previsioni-domanda?settimane=${settimane}`
      : `/analytics/previsioni-domanda?sede_id=${sedeId}&settimane=${settimane}`,
    t
  );

// --- Admin: gestione utenti (creazione operatori, cambio ruolo) ---
export type UtenteAdminOut = { id: number; email: string; ruolo: string; cliente_id: number | null; sede_id: number | null };
export type UtenteAdminIn = { email: string; password?: string | null; ruolo: string; sede_id?: number | null; cliente_id?: number | null };

export const getUtenti = (t: string) => request<UtenteAdminOut[]>("/admin/utenti", t);

export const createUtente = (t: string, dati: UtenteAdminIn) =>
  request<UtenteAdminOut>("/admin/utenti", t, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dati),
  });

export const aggiornaUtente = (t: string, id: number, dati: UtenteAdminIn) =>
  request<UtenteAdminOut>(`/admin/utenti/${id}`, t, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dati),
  });

export const eliminaUtente = (t: string, id: number) =>
  request<void>(`/admin/utenti/${id}`, t, { method: "DELETE" });

/** Decode JWT payload (display only — the server is the authority). */
export function decodeJwt(token: string): Record<string, unknown> | null {
  try {
    const p = token.split(".")[1] ?? "";
    return JSON.parse(atob(p.replace(/-/g, "+").replace(/_/g, "/")));
  } catch {
    return null;
  }
}