import { createFileRoute, useNavigate, useSearch } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { Calendar, CalendarClock, Car, ChevronLeft, Loader2, Truck, Bike, XCircle, CheckCircle, AlertCircle, Clock, MapPin, ArrowLeft, History, Plus, Search, type LucideIcon } from "lucide-react";
import { annullaPrenotazione, getMyPrenotazioni, prorogaPrenotazione, type PrenotazioneOut } from "@/lib/api";
import { readSession, clearSession, type Session } from "@/lib/session";
import { nomeVeicolo, specificheVeicolo, TIPO, STATO_PREN, SEDE_LABELS } from "@/lib/labels";
import { Logo } from "../index";
import { FotoVeicolo } from "@/components/FotoVeicolo";

export const Route = createFileRoute("/clienti/prenotazioni")({
  head: () => ({
    meta: [
      { title: "Le mie prenotazioni · Buby Rent" },
      { name: "description", content: "Visualizza e gestisci le tue prenotazioni Buby Rent: storiche, attive e future." },
      { property: "og:title", content: "Le mie prenotazioni · Buby Rent" },
      { property: "og:description", content: "Gestisci le tue prenotazioni noleggio." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  validateSearch: (search: Record<string, unknown>) => ({
    success: search["success"] ? String(search["success"]) : undefined,
    id: search["id"] ? String(search["id"]) : undefined,
  }),
  component: PrenotazioniPage,
});

const TIPO_ICONS: Record<string, LucideIcon> = {
  auto: Car,
  furgone: Truck,
  ebike: Bike,
};

const TIPO_LABELS: Record<string, string> = {
  auto: "Auto",
  furgone: "Furgone",
  ebike: "E-bike",
};

const STATO_CONFIG: Record<string, { label: string; icon: typeof Calendar; tone: string }> = {
  richiesta: { label: "Richiesta", icon: Clock, tone: "bg-info/12 text-info" },
  confermata: { label: "Confermata", icon: CheckCircle, tone: "bg-success/12 text-success" },
  in_corso: { label: "In corso", icon: Calendar, tone: "bg-primary/12 text-primary" },
  conclusa: { label: "Conclusa", icon: CheckCircle, tone: "bg-muted text-muted-foreground" },
  annullata: { label: "Annullata", icon: XCircle, tone: "bg-destructive/12 text-destructive" },
};

function PrenotazioniPage() {
  const navigate = useNavigate();
  const search = useSearch({ from: "/clienti/prenotazioni" });
  const [session, setSession] = useState<Session | null>(null);
  const [prenotazioni, setPrenotazioni] = useState<PrenotazioneOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [dettaglioApertoId, setDettaglioApertoId] = useState<number | null>(null);
  const [annullamentoInCorsoId, setAnnullamentoInCorsoId] = useState<number | null>(null);
  const [prorogaApertaId, setProrogaApertaId] = useState<number | null>(null);
  const [nuovaFineInput, setNuovaFineInput] = useState<string>("");
  const [prorogaInCorsoId, setProrogaInCorsoId] = useState<number | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  useEffect(() => {
    const s = readSession();
    if (!s) navigate({ to: "/clienti/login" });
    else setSession(s);
  }, [navigate]);

  useEffect(() => {
    if (!session) return;
    loadPrenotazioni();
  }, [session]);

  useEffect(() => {
    if (search.success && search.id) {
      // Show success toast/notification
      console.log("Prenotazione creata con successo:", search.id);
    }
  }, [search.success, search.id]);

  async function loadPrenotazioni() {
    setLoading(true);
    try {
      const data = await getMyPrenotazioni(session!.token);
      setPrenotazioni(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Errore caricamento prenotazioni");
    } finally {
      setLoading(false);
    }
  }

  async function handleAnnulla(prenotazioneId: number) {
    if (!session || !window.confirm("Vuoi annullare questa prenotazione?")) return;

    setAnnullamentoInCorsoId(prenotazioneId);
    setError(null);
    try {
      const aggiornata = await annullaPrenotazione(session.token, prenotazioneId);
      setPrenotazioni((correnti) =>
        correnti.map((prenotazione) =>
          prenotazione.id === prenotazioneId ? aggiornata : prenotazione,
        ),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Errore durante l'annullamento");
    } finally {
      setAnnullamentoInCorsoId(null);
    }
  }

  function toDatetimeLocal(iso: string, extraHours = 0) {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return "";
    dt.setHours(dt.getHours() + extraHours);
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
  }

  function apriProroga(p: PrenotazioneOut) {
    if (prorogaApertaId === p.id) {
      setProrogaApertaId(null);
      return;
    }
    setError(null);
    setSuccessMsg(null);
    setNuovaFineInput(toDatetimeLocal(p.fine, 24));
    setProrogaApertaId(p.id);
  }

  async function handleProroga(prenotazioneId: number) {
    if (!session || !nuovaFineInput) return;
    setProrogaInCorsoId(prenotazioneId);
    setError(null);
    setSuccessMsg(null);
    try {
      const aggiornata = await prorogaPrenotazione(session.token, prenotazioneId, nuovaFineInput);
      setPrenotazioni((correnti) =>
        correnti.map((prenotazione) =>
          prenotazione.id === prenotazioneId ? aggiornata : prenotazione,
        ),
      );
      setProrogaApertaId(null);
      setSuccessMsg(`Prenotazione BR-${String(prenotazioneId).padStart(6, "0")} prorogata al ${formatDate(aggiornata.fine)}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Errore durante la proroga");
    } finally {
      setProrogaInCorsoId(null);
    }
  }

  function formatDate(d: string) {
    return new Date(d).toLocaleDateString("it-IT", { weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
  }

  function formatDateShort(d: string) {
    return new Date(d).toLocaleDateString("it-IT", { day: "2-digit", month: "short" });
  }

  function getStatoConfig(stato: string) {
    return STATO_CONFIG[stato] || { label: stato, icon: Calendar, tone: "bg-muted text-muted-foreground" };
  }

  if (!session) return null;

  const activePrenotazioni = prenotazioni.filter((p) => ["richiesta", "confermata", "in_corso"].includes(p.stato));
  const pastPrenotazioni = prenotazioni.filter((p) => ["conclusa", "annullata"].includes(p.stato));

  return (
    <div className="flex min-h-screen bg-background">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-brand-deep p-5 text-brand-deep-foreground md:flex">
        <div className="flex items-center gap-3 px-2"><Logo /><span className="font-display text-lg font-semibold">Buby Rent</span></div>
        <nav className="mt-10 space-y-1 text-sm">
          <a href="/clienti/veicoli" className="flex items-center gap-3 rounded-lg px-3 py-2.5 transition opacity-70 hover:bg-brand-deep-foreground/10 hover:opacity-100">
            <Car className="h-4 w-4" /> Cerca veicoli
          </a>
          <a href="/clienti/prenotazioni" className="flex items-center gap-3 rounded-lg bg-gradient-brand font-semibold shadow-glow px-3 py-2.5 transition">
            <Calendar className="h-4 w-4" /> Le mie prenotazioni
          </a>
          <a href="/clienti/segnalazioni" className="flex items-center gap-3 rounded-lg px-3 py-2.5 transition opacity-70 hover:bg-brand-deep-foreground/10 hover:opacity-100">
            <AlertCircle className="h-4 w-4" /> Segnala un danno
          </a>
        </nav>
        <div className="mt-auto rounded-xl bg-brand-deep-foreground/8 p-4 text-sm">
          <div className="truncate font-semibold">{session.user.email}</div>
          <div className="opacity-60">Area clienti</div>
          <button onClick={() => { clearSession(); navigate({ to: "/clienti/login" }); }}
            className="mt-3 flex items-center gap-2 text-primary hover:brightness-125"><ArrowLeft className="h-4 w-4" /> Esci</button>
        </div>
      </aside>

      <main className="min-w-0 flex-1 px-6 py-8 lg:px-10">
        <header className="flex flex-wrap items-end justify-between gap-4 mb-8">
          <div>
            <h1 className="text-3xl font-semibold">Le mie prenotazioni</h1>
            <p className="text-sm text-muted-foreground">{prenotazioni.length} prenotazion{prenotazioni.length === 1 ? "e" : "i"} total{prenotazioni.length === 1 ? "e" : "i"}</p>
          </div>
          <div className="flex items-center gap-3">
            <a href="/clienti/veicoli" className="h-11 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow px-4 transition hover:brightness-110 flex items-center gap-2">
              <Plus className="h-4 w-4" /> Nuova prenotazione
            </a>
          </div>
        </header>

        {error && (
          <div role="alert" className="mb-6 rounded-xl border border-destructive/30 bg-destructive/8 p-4 text-sm text-destructive">{error}</div>
        )}
        {successMsg && (
          <div role="status" className="mb-6 rounded-xl border border-success/30 bg-success/10 p-4 text-sm text-success">{successMsg}</div>
        )}

        {/* Active Bookings */}
        <section className="mb-10">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-2xl font-semibold">Prenotazioni attive</h2>
            <span className="rounded-full bg-primary/10 px-3 py-1 text-sm font-semibold text-primary">{activePrenotazioni.length}</span>
          </div>

          {activePrenotazioni.length > 0 ? (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {activePrenotazioni.map((p) => {
                const statoConfig = getStatoConfig(p.stato);
                const Icon = statoConfig.icon;
                const TipoIcon = p.veicolo?.tipo ? (TIPO_ICONS[p.veicolo.tipo] || Car) : Car;

                return (
                  <article key={p.id} className="rounded-2xl border bg-card p-5 shadow-card hover:shadow-lg transition">
                    <FotoVeicolo
                      veicolo={p.veicolo}
                      alt={nomeVeicolo(p.veicolo) || p.veicolo?.targa || `Veicolo #${p.veicolo_id}`}
                      className="mb-3 aspect-[16/10] w-full"
                    />
                    <div className="flex items-start justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <TipoIcon className="h-6 w-6 text-primary" />
                        <div>
                          <p className="font-display font-semibold">{nomeVeicolo(p.veicolo) || p.veicolo?.targa || `Veicolo #${p.veicolo_id}`}</p>
                          <p className="text-sm text-muted-foreground">
                            {[p.veicolo?.targa, p.veicolo?.tipologia ?? TIPO_LABELS[p.veicolo?.tipo ?? "auto"], (p.veicolo?.sede_id != null && SEDE_LABELS[p.veicolo.sede_id]) || `Sede ${p.veicolo?.sede_id ?? "?"}`]
                              .filter(Boolean)
                              .join(" · ")}
                          </p>
                          {specificheVeicolo(p.veicolo) && (
                            <p className="text-xs text-muted-foreground">{specificheVeicolo(p.veicolo)}</p>
                          )}
                        </div>
                      </div>
                      <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${statoConfig.tone}`}>
                        <Icon className="h-3 w-3 mr-1" /> {statoConfig.label}
                      </span>
                    </div>

                    <div className="space-y-2 text-sm">
                      <div className="flex items-center gap-2 text-muted-foreground">
                        <Calendar className="h-4 w-4" />
                        <span>Ritiro: {formatDate(p.inizio)}</span>
                      </div>
                      <div className="flex items-center gap-2 text-muted-foreground">
                        <CalendarClock className="h-4 w-4" />
                        <span>Riconsegna: {formatDate(p.fine)}</span>
                      </div>
                      {p.veicolo && (
                        <div className="flex items-center gap-2 text-muted-foreground">
                          <MapPin className="h-4 w-4" />
                          <span>{SEDE_LABELS[p.veicolo.sede_id] ?? `Sede ${p.veicolo.sede_id}`} · {p.veicolo.km.toLocaleString("it-IT")} km</span>
                        </div>
                      )}
                    </div>

                    <div className="mt-4 pt-3 border-t flex flex-wrap gap-2">
                      <button
                        type="button"
                        aria-expanded={dettaglioApertoId === p.id}
                        onClick={() => setDettaglioApertoId(dettaglioApertoId === p.id ? null : p.id)}
                        className="flex-1 h-10 rounded-lg border font-semibold text-sm transition hover:bg-accent"
                      >
                        {dettaglioApertoId === p.id ? "Chiudi dettagli" : "Dettagli"}
                      </button>
                      {p.stato === "confermata" || p.stato === "in_corso" ? (
                        <button
                          type="button"
                          aria-expanded={prorogaApertaId === p.id}
                          onClick={() => apriProroga(p)}
                          className="flex-1 h-10 rounded-lg border border-primary/40 text-primary font-semibold text-sm transition hover:bg-primary/10"
                        >
                          Proroga
                        </button>
                      ) : null}
                      {p.stato === "confermata" || p.stato === "richiesta" ? (
                        <button
                          type="button"
                          disabled={annullamentoInCorsoId === p.id}
                          onClick={() => { void handleAnnulla(p.id); }}
                          className="flex-1 h-10 rounded-lg border border-destructive/30 text-destructive font-semibold text-sm transition hover:bg-destructive/10 disabled:opacity-60"
                        >
                          {annullamentoInCorsoId === p.id ? "Annullamento..." : "Annulla"}
                        </button>
                      ) : null}
                    </div>
                    {prorogaApertaId === p.id && (
                      <form
                        className="mt-3 space-y-2 rounded-xl border bg-muted/30 p-3"
                        onSubmit={(e) => { e.preventDefault(); void handleProroga(p.id); }}
                      >
                        <label className="block text-xs font-medium text-muted-foreground">
                          Nuova data e ora di riconsegna
                          <input
                            type="datetime-local"
                            required
                            min={toDatetimeLocal(p.fine)}
                            aria-label={`Nuova riconsegna prenotazione ${p.id}`}
                            value={nuovaFineInput}
                            onChange={(e) => setNuovaFineInput(e.target.value)}
                            className="mt-1 w-full rounded-lg border bg-background px-3 py-1.5 text-sm text-foreground"
                          />
                        </label>
                        <div className="flex gap-2">
                          <button
                            type="submit"
                            disabled={prorogaInCorsoId === p.id || !nuovaFineInput}
                            className="flex-1 h-9 rounded-lg bg-gradient-brand text-xs font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60"
                          >
                            {prorogaInCorsoId === p.id ? "Proroga..." : "Conferma proroga"}
                          </button>
                          <button
                            type="button"
                            onClick={() => setProrogaApertaId(null)}
                            className="h-9 rounded-lg border px-3 text-xs font-semibold transition hover:bg-accent"
                          >
                            Chiudi
                          </button>
                        </div>
                      </form>
                    )}
                    {dettaglioApertoId === p.id && (
                      <dl className="mt-4 space-y-2 border-t pt-3 text-sm">
                        <div className="flex justify-between gap-4">
                          <dt className="text-muted-foreground">Codice prenotazione</dt>
                          <dd className="font-medium">BR-{String(p.id).padStart(6, "0")}</dd>
                        </div>
                        <div className="flex justify-between gap-4">
                          <dt className="text-muted-foreground">Veicolo</dt>
                          <dd className="font-medium text-right">
                            {[nomeVeicolo(p.veicolo), p.veicolo?.targa].filter(Boolean).join(" · ") || `Veicolo #${p.veicolo_id}`}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-4">
                          <dt className="text-muted-foreground">Sede</dt>
                          <dd className="font-medium">
                            {(p.veicolo?.sede_id != null && SEDE_LABELS[p.veicolo.sede_id]) || `Sede ${p.veicolo?.sede_id ?? "?"}`}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-4">
                          <dt className="text-muted-foreground">RC Auto</dt>
                          <dd className="font-medium">Inclusa</dd>
                        </div>
                        {p.assistenza_stradale && (
                          <div className="flex justify-between gap-4">
                            <dt className="text-muted-foreground">Assistenza stradale 24/7</dt>
                            <dd className="font-medium">Selezionata</dd>
                          </div>
                        )}
                        {p.km_illimitati && (
                          <div className="flex justify-between gap-4">
                            <dt className="text-muted-foreground">Km illimitati</dt>
                            <dd className="font-medium">Selezionati</dd>
                          </div>
                        )}
                      </dl>
                    )}
                  </article>
                )}
              )}
            </div>
          ) : (
            <div className="rounded-2xl border bg-card p-12 text-center">
              <Calendar className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
              <h3 className="text-xl font-semibold mb-2">Nessuna prenotazione attiva</h3>
              <p className="text-muted-foreground mb-6">Quando prenoti un veicolo, apparirà qui.</p>
              <a href="/clienti/veicoli" className="inline-flex items-center gap-2 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow px-5 py-2.5 transition hover:brightness-110">
                <Plus className="h-4 w-4" /> Prenota ora
              </a>
            </div>
          )}
        </section>

        {/* Past Bookings */}
        <section>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-2xl font-semibold">Storico prenotazioni</h2>
            <span className="rounded-full bg-muted px-3 py-1 text-sm font-semibold text-muted-foreground">{pastPrenotazioni.length}</span>
          </div>

          {pastPrenotazioni.length > 0 ? (
            <div className="rounded-2xl border bg-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-muted/50 text-left text-xs uppercase tracking-wide text-muted-foreground">
                    <tr>
                      <th className="pb-3 px-4">Veicolo</th>
                      <th className="pb-3 px-4">Sede</th>
                      <th className="pb-3 px-4">Ritiro</th>
                      <th className="pb-3 px-4">Riconsegna</th>
                      <th className="pb-3 px-4">Stato</th>
                      <th className="pb-3 px-4 text-right">Totale</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pastPrenotazioni.slice().reverse().map((p) => {
                      const statoConfig = getStatoConfig(p.stato);
                      const Icon = statoConfig.icon;
                      return (
                        <tr key={p.id} className="border-t hover:bg-muted/30">
                          <td className="py-3 px-4">
                            <div className="flex items-center gap-3">
                              <FotoVeicolo
                                veicolo={p.veicolo}
                                alt={nomeVeicolo(p.veicolo) || p.veicolo?.targa || `Veicolo #${p.veicolo_id}`}
                                className="h-10 w-16 shrink-0 rounded-lg"
                                hoverZoom={false}
                              />
                              <div>
                                <div className="font-semibold">{nomeVeicolo(p.veicolo) || p.veicolo?.targa || `#${p.veicolo_id}`}</div>
                                {nomeVeicolo(p.veicolo) && p.veicolo?.targa && (
                                  <div className="text-xs text-muted-foreground">{p.veicolo.targa}</div>
                                )}
                              </div>
                            </div>
                          </td>
                          <td className="py-3 px-4 text-muted-foreground">{(p.veicolo?.sede_id != null && SEDE_LABELS[p.veicolo.sede_id]) || `Sede ${p.veicolo?.sede_id ?? "?"}`}</td>
                          <td className="py-3 px-4">{formatDateShort(p.inizio)}</td>
                          <td className="py-3 px-4">{formatDateShort(p.fine)}</td>
                          <td className="py-3 px-4">
                            <span className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold ${statoConfig.tone}`}>
                              <Icon className="h-3 w-3" /> {statoConfig.label}
                            </span>
                          </td>
                          <td className="py-3 px-4 text-right font-semibold text-muted-foreground">—</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border bg-card p-12 text-center">
              <History className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
              <h3 className="text-xl font-semibold mb-2">Nessuno storico</h3>
              <p className="text-muted-foreground">Le prenotazioni completate e annullate appariranno qui.</p>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

function formatDate(d: string) {
  return new Date(d).toLocaleDateString("it-IT", { weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

function formatDateShort(d: string) {
  return new Date(d).toLocaleDateString("it-IT", { day: "2-digit", month: "short" });
}