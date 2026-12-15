import { createFileRoute, useNavigate, useSearch } from "@tanstack/react-router";
import { useEffect, useState, type FormEvent } from "react";
import { Calendar, CalendarClock, Car, ChevronLeft, Loader2, ShieldCheck, Sparkles, Truck, Bike, AlertCircle, CheckCircle, CreditCard, User, type LucideIcon } from "lucide-react";
import { createPrenotazione, getPrevisioneMigliorPrezzo, getVeicoliDisponibili, type VeicoloDisponibile, type PrevisionePrezzo } from "@/lib/api";
import { readSession, clearSession, type Session } from "@/lib/session";
import { nomeVeicolo, specificheVeicolo, TIPO, SEDE_LABELS } from "@/lib/labels";
import {
  ORA_RICONSEGNA_DEFAULT,
  ORA_RITIRO_DEFAULT,
  calcolaGiorniNoleggio,
  formattaDataOra,
  normalizzaIsoPeriodo,
} from "@/lib/utils";
import { Logo } from "../index";
import { FotoVeicolo } from "@/components/FotoVeicolo";

export const Route = createFileRoute("/clienti/prenotazione")({
  head: () => ({
    meta: [
      { title: "Conferma prenotazione · Buby Rent" },
      { name: "description", content: "Conferma la tua prenotazione Buby Rent. Riepilogo prezzi, date e dettagli veicolo." },
      { property: "og:title", content: "Conferma prenotazione · Buby Rent" },
      { property: "og:description", content: "Riepilogo e conferma prenotazione veicolo." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  validateSearch: (search: Record<string, unknown>) => ({
    veicolo_id: search["veicolo_id"] ? Number(search["veicolo_id"]) : undefined,
    sede_id: search["sede_id"] ? Number(search["sede_id"]) : undefined,
    da: search["da"] ? String(search["da"]) : undefined,
    a: search["a"] ? String(search["a"]) : undefined,
  }),
  component: PrenotazionePage,
});

const TIPO_ICONS: Record<string, LucideIcon> = {
  auto: Car,
  furgone: Truck,
  ebike: Bike,
};

function getTipoIcon(tipo: string): LucideIcon {
  return TIPO_ICONS[tipo] || Car;
}

const TIPO_LABELS: Record<string, string> = {
  auto: "Auto",
  furgone: "Furgone",
  ebike: "E-bike",
};

function PrenotazionePage() {
  const navigate = useNavigate({ from: "/clienti/prenotazione" });
  const search = useSearch({ from: "/clienti/prenotazione" });
  const [session, setSession] = useState<Session | null>(null);
  const [veicolo, setVeicolo] = useState<VeicoloDisponibile | null>(null);
  const [previsione, setPrevisione] = useState<PrevisionePrezzo | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formData, setFormData] = useState({
    nome_guidatore: "",
    email_guidatore: "",
    telefono: "",
    note: "",
    assicurazione_extra: false,
    assistenza_stradale: false,
    km_illimitati: false,
  });

  const daIso = normalizzaIsoPeriodo(search.da, ORA_RITIRO_DEFAULT);
  const aIso = normalizzaIsoPeriodo(search.a, ORA_RICONSEGNA_DEFAULT);

  useEffect(() => {
    const s = readSession();
    if (!s) navigate({ to: "/clienti/login" });
    else setSession(s);
  }, [navigate]);

  useEffect(() => {
    if (!session) return;
    if (!search.veicolo_id || !search.sede_id || !daIso || !aIso) {
      navigate({
        to: "/clienti/veicoli",
        search: {
          sede_id: search.sede_id,
          da: daIso,
          a: aIso,
          tipo: undefined,
        },
      });
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setVeicolo(null);
    setPrevisione(null);
    setError(null);

    (async () => {
      try {
        const veicoli = await getVeicoliDisponibili(
          session.token,
          { sede_id: search.sede_id!, da: daIso, a: aIso },
          controller.signal,
        );
        if (controller.signal.aborted) return;
        const v = veicoli.find((item) => item.id === search.veicolo_id) ?? null;
        setVeicolo(v);

        if (v) {
          try {
            const prev = await getPrevisioneMigliorPrezzo(
              session.token,
              {
                sede_id: search.sede_id!,
                veicolo_tipo: v.tipo,
                data_inizio: daIso,
                data_fine: aIso,
              },
              controller.signal,
            );
            if (!controller.signal.aborted) setPrevisione(prev);
          } catch {
            // Ignora errori sulle previsioni prezzo
          }
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : "Errore caricamento veicolo");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    })();

    return () => controller.abort();
  }, [session, search.veicolo_id, search.sede_id, daIso, aIso, navigate]);

  function formatPrice(price?: number) {
    if (price == null) return "Da definire";
    return new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" }).format(price);
  }

  function getDailyPrice(): number | undefined {
    if (previsione?.prezzo_giornaliero_previsto) return previsione.prezzo_giornaliero_previsto;
    if (veicolo?.prezzo_giornaliero) return veicolo.prezzo_giornaliero;
    return undefined;
  }

  function calculateDays() {
    if (!daIso || !aIso) return 1;
    return calcolaGiorniNoleggio(daIso, aIso);
  }

  function calculateTotal(): number | undefined {
    const days = calculateDays();
    const daily = getDailyPrice();
    if (!daily) return undefined;
    return daily * days;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!veicolo || !daIso || !aIso) return;

    // Basic validation
    if (!formData.nome_guidatore.trim() || !formData.email_guidatore.trim()) {
      setError("Nome ed email del guidatore sono obbligatori");
      return;
    }
    if (
      formData.km_illimitati &&
      veicolo.supplemento_km_illimitati_giorno_eur == null
    ) {
      setError(
        "Il supplemento per i km illimitati non è disponibile per questo veicolo o periodo",
      );
      return;
    }
    if (
      formData.assistenza_stradale &&
      veicolo.assistenza_stradale_giorno_eur == null
    ) {
      setError(
        "L'assistenza stradale non è disponibile per questo veicolo o periodo",
      );
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      const prenotazione = await createPrenotazione(session!.token, {
        veicolo_id: veicolo.id,
        inizio: daIso,
        fine: aIso,
        assistenza_stradale: formData.assistenza_stradale,
        km_illimitati: formData.km_illimitati,
      });
      navigate({ to: "/clienti/prenotazioni", search: { success: "true", id: String(prenotazione.id) } });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Errore durante la prenotazione");
    } finally {
      setSubmitting(false);
    }
  }

  if (!session) return null;

  if (loading) {
    return (
      <div className="flex min-h-screen bg-background">
        <main className="min-w-0 flex-1 px-6 py-8 lg:px-10 flex items-center justify-center">
          <div className="text-center">
            <div className="h-12 w-12 animate-spin rounded-full border-4 border-primary/30 border-t-primary mx-auto mb-4" />
            <p className="text-muted-foreground">Caricamento prenotazione...</p>
          </div>
        </main>
      </div>
    );
  }

  if (!veicolo) {
    return (
      <div className="flex min-h-screen bg-background">
        <main className="min-w-0 flex-1 px-6 py-8 lg:px-10 flex items-center justify-center">
          <div className="text-center">
            <AlertCircle className="h-12 w-12 mx-auto text-destructive/50 mb-4" />
            <h2 className="text-xl font-semibold mb-2">Veicolo non trovato</h2>
            <p className="text-muted-foreground mb-6">Il veicolo selezionato non è più disponibile.</p>
            <button onClick={() => navigate({ to: "/clienti/veicoli", search: { sede_id: search.sede_id, da: daIso, a: aIso, tipo: undefined } })} className="px-4 py-2 rounded-lg bg-primary text-primary-foreground">
              Torna alla ricerca
            </button>
          </div>
        </main>
      </div>
    );
  }

  const Icon = getTipoIcon(veicolo.tipo);
  const days = calculateDays();
  const total = calculateTotal();
  const dailyPrice = getDailyPrice();
  const supplementoKm = veicolo.supplemento_km_illimitati_giorno_eur;
  const supplementoAssistenza = veicolo.assistenza_stradale_giorno_eur != null
    ? veicolo.assistenza_stradale_giorno_eur * days
    : null;
  const extraNonDisponibile =
    (formData.assistenza_stradale && supplementoAssistenza == null) ||
    (formData.km_illimitati && supplementoKm == null);
  const totaleStimato =
    total == null || extraNonDisponibile
      ? undefined
      : total +
        (formData.assicurazione_extra ? 15 * days : 0) +
        (formData.km_illimitati && supplementoKm != null
          ? supplementoKm * days
          : 0) +
        (formData.assistenza_stradale && supplementoAssistenza != null
          ? supplementoAssistenza
          : 0);

  return (
    <div className="flex min-h-screen bg-background">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-brand-deep p-5 text-brand-deep-foreground md:flex">
        <div className="flex items-center gap-3 px-2"><Logo /><span className="font-display text-lg font-semibold">Buby Rent</span></div>
        <nav className="mt-10 space-y-1 text-sm">
          <a href="/clienti/veicoli" className="flex items-center gap-3 rounded-lg px-3 py-2.5 transition opacity-70 hover:bg-brand-deep-foreground/10 hover:opacity-100">
            <Car className="h-4 w-4" /> Cerca veicoli
          </a>
          <a href="/clienti/prenotazioni" className="flex items-center gap-3 rounded-lg bg-gradient-brand font-semibold shadow-glow px-3 py-2.5 transition">
            <CalendarClock className="h-4 w-4" /> Le mie prenotazioni
          </a>
          <a href="/clienti/segnalazioni" className="flex items-center gap-3 rounded-lg px-3 py-2.5 transition opacity-70 hover:bg-brand-deep-foreground/10 hover:opacity-100">
            <AlertCircle className="h-4 w-4" /> Segnala un danno
          </a>
        </nav>
        <div className="mt-auto rounded-xl bg-brand-deep-foreground/8 p-4 text-sm">
          <div className="truncate font-semibold">{session.user.email}</div>
          <div className="opacity-60">Area clienti</div>
          <button onClick={() => { clearSession(); navigate({ to: "/clienti/login" }); }}
            className="mt-3 flex items-center gap-2 text-primary hover:brightness-125"><ChevronLeft className="h-4 w-4" /> Esci</button>
        </div>
      </aside>

      <main className="min-w-0 flex-1 px-6 py-8 lg:px-10">
        <header className="flex flex-wrap items-end justify-between gap-4 mb-8">
          <div>
            <button onClick={() => navigate({ to: "/clienti/veicoli", search: { sede_id: search.sede_id, da: daIso, a: aIso, tipo: undefined } })} className="mb-2 flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
              <ChevronLeft className="h-4 w-4" /> Indietro
            </button>
            <h1 className="text-3xl font-semibold">Conferma prenotazione</h1>
          </div>
          <div className="flex items-center gap-3">
            <span className="rounded-full bg-secondary/10 px-3 py-1 text-xs font-semibold text-secondary">
              {session.user.email}
            </span>
          </div>
        </header>

        {error && (
          <div className="mb-6 rounded-xl border border-destructive/30 bg-destructive/8 p-4 text-sm text-destructive flex items-center gap-2">
            <AlertCircle className="h-4 w-4" /> {error}
          </div>
        )}

        <div className="grid gap-8 lg:grid-cols-[1fr_420px]">
          <section className="space-y-6">
            {/* Vehicle Summary Card */}
            <div className="rounded-2xl border bg-card p-5 shadow-card">
              <div className="flex flex-col sm:flex-row sm:items-center gap-4">
                <FotoVeicolo
                  veicolo={veicolo}
                  alt={nomeVeicolo(veicolo) || veicolo.targa}
                  className="aspect-[16/10] w-full sm:w-48 shrink-0"
                  hoverZoom={false}
                />
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="flex items-center gap-1.5">
                      <Icon className="h-5 w-5 text-primary" />
                      <span className="font-display font-semibold text-xl">{nomeVeicolo(veicolo) || veicolo.targa}</span>
                    </div>
                    {nomeVeicolo(veicolo) && (
                      <span className="text-sm text-muted-foreground">{veicolo.targa}</span>
                    )}
                    <span className="rounded-full bg-secondary/10 px-2 py-0.5 text-xs font-semibold text-secondary">
                      {veicolo.tipologia ?? TIPO_LABELS[veicolo.tipo] ?? TIPO[veicolo.tipo] ?? veicolo.tipo}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
                    <span className="flex items-center gap-1"><User className="h-3 w-3" /> {SEDE_LABELS[veicolo.sede_id] ?? `Sede ${veicolo.sede_id}`}</span>
                    {specificheVeicolo(veicolo) && <span>{specificheVeicolo(veicolo)}</span>}
                    <span className="flex items-center gap-1"><Car className="h-3 w-3" /> {veicolo.km.toLocaleString("it-IT")} km</span>
                    <span className="flex items-center gap-1"><Calendar className="h-3 w-3" /> {days} {days === 1 ? "giorno" : "giorni"}</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Dates Card */}
            <div className="rounded-2xl border bg-card p-5 shadow-card">
              <h3 className="text-lg font-semibold mb-4 flex items-center gap-2"><CalendarClock className="h-5 w-5 text-primary" /> Date noleggio</h3>
              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-lg bg-muted/50 p-4">
                  <p className="text-xs text-muted-foreground mb-1">Ritiro</p>
                  <p className="font-semibold">{formattaDataOra(daIso!, "lungo")}</p>
                </div>
                <div className="rounded-lg bg-muted/50 p-4">
                  <p className="text-xs text-muted-foreground mb-1">Riconsegna</p>
                  <p className="font-semibold">{formattaDataOra(aIso!, "lungo")}</p>
                </div>
              </div>
            </div>

            {/* Driver Info Form */}
            <div className="rounded-2xl border bg-card p-5 shadow-card">
              <h3 className="text-lg font-semibold mb-4 flex items-center gap-2"><User className="h-5 w-5 text-primary" /> Dati guidatore</h3>
              <form id="prenotazione-form" onSubmit={handleSubmit} className="space-y-4">
                <div className="grid gap-4 md:grid-cols-2">
                  <div>
                    <label className="block text-sm font-medium mb-1.5">Nome guidatore <span className="text-destructive">*</span></label>
                    <input type="text" required value={formData.nome_guidatore} onChange={(e) => setFormData({ ...formData, nome_guidatore: e.target.value })} placeholder="Mario Rossi" className="h-11 w-full rounded-lg border bg-background px-3 text-sm" />
                  </div>
                  <div>
                    <label className="block text-sm font-medium mb-1.5">Email guidatore <span className="text-destructive">*</span></label>
                    <input type="email" required value={formData.email_guidatore} onChange={(e) => setFormData({ ...formData, email_guidatore: e.target.value })} placeholder="mario@email.it" className="h-11 w-full rounded-lg border bg-background px-3 text-sm" />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1.5">Telefono</label>
                  <input type="tel" value={formData.telefono} onChange={(e) => setFormData({ ...formData, telefono: e.target.value })} placeholder="+39 3XX XXXXXXX" className="h-11 w-full rounded-lg border bg-background px-3 text-sm" />
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1.5">Note (opzionale)</label>
                  <textarea value={formData.note} onChange={(e) => setFormData({ ...formData, note: e.target.value })} placeholder="Richieste particolari..." rows={3} className="h-24 w-full rounded-lg border bg-background px-3 text-sm resize-none" />
                </div>
                <label className="flex items-start gap-2">
                  <input type="checkbox" checked={formData.assicurazione_extra} onChange={(e) => setFormData({ ...formData, assicurazione_extra: e.target.checked })} className="mt-1 h-4 w-4 rounded border-input bg-background text-primary focus:ring-primary" />
                  <span className="text-sm">Assicurazione extra (riduzione franchigia) - <strong>+15€/giorno</strong></span>
                </label>
                <div className="border-t pt-4 space-y-3">
                  <p className="text-sm font-semibold">Opzioni aggiuntive</p>
                  <label className="flex items-start gap-2">
                    <input
                      type="checkbox"
                      checked={formData.assistenza_stradale}
                      onChange={(e) => setFormData({ ...formData, assistenza_stradale: e.target.checked })}
                      className="mt-1 h-4 w-4 rounded border-input bg-background text-primary focus:ring-primary"
                    />
                    <span className="text-sm">
                      Assistenza stradale 24/7
                      <span className="block text-xs text-muted-foreground">Tariffa non ancora definita</span>
                    </span>
                  </label>
                  <label className="flex items-start gap-2">
                    <input
                      type="checkbox"
                      checked={formData.km_illimitati}
                      onChange={(e) => setFormData({ ...formData, km_illimitati: e.target.checked })}
                      className="mt-1 h-4 w-4 rounded border-input bg-background text-primary focus:ring-primary"
                    />
                    <span className="text-sm">
                      Km illimitati
                      <span className="block text-xs text-muted-foreground">
                        {supplementoKm == null
                          ? "Tariffa non disponibile per questo veicolo o periodo"
                          : `${formatPrice(supplementoKm)} al giorno`}
                      </span>
                    </span>
                  </label>
                </div>
              </form>
            </div>
          </section>

          <aside className="lg:sticky lg:top-24 space-y-6">
            {/* Price Summary Card */}
            <div className="rounded-2xl border bg-card p-5 shadow-card">
              <h3 className="text-lg font-semibold mb-4 flex items-center gap-2"><Sparkles className="h-5 w-5 text-primary" /> Riepilogo prezzo</h3>

              <div className="space-y-3">
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Tariffa giornaliera</span>
                  <span className="font-semibold">{formatPrice(dailyPrice)}</span>
                </div>
                {previsione && (
                  <div className="flex items-center gap-1.5 text-xs text-success bg-success/5 px-2 py-1 rounded">
                    <CheckCircle className="h-3 w-3" /> Prezzo da modello predittivo (confidence: {Math.round((previsione.confidence_score || 0) * 100)}%)
                  </div>
                )}

                <div className="flex justify-between text-sm border-t pt-3">
                  <span className="text-muted-foreground">{days} {days === 1 ? "giorno" : "giorni"} × {formatPrice(dailyPrice)}</span>
                  <span className="font-semibold">{formatPrice(total)}</span>
                </div>

                {formData.assicurazione_extra && (
                  <div className="flex justify-between text-sm text-orange-600">
                    <span>Assicurazione extra ({days} giorni × 15€)</span>
                    <span className="font-semibold">{formatPrice(15 * days)}</span>
                  </div>
                )}
                {formData.assistenza_stradale && (
                  <div className="flex justify-between text-sm text-orange-600">
                    <span>Assistenza stradale 24/7 ({days} {days === 1 ? "giorno" : "giorni"})</span>
                    <span className="font-semibold">
                      {veicolo.assistenza_stradale_giorno_eur == null
                        ? "Da definire"
                        : formatPrice(veicolo.assistenza_stradale_giorno_eur * days)}
                    </span>
                  </div>
                )}
                {formData.km_illimitati && (
                  <div className="flex justify-between text-sm text-orange-600">
                    <span>Km illimitati ({days} giorni)</span>
                    <span className="font-semibold">
                      {supplementoKm == null
                        ? "Da definire"
                        : formatPrice(supplementoKm * days)}
                    </span>
                  </div>
                )}

                <div className="flex justify-between text-lg font-semibold border-t pt-3">
                  <span>Totale stimato</span>
                  <span>{formatPrice(totaleStimato)}</span>
                </div>
              </div>

              <div className="mt-4 p-3 rounded-lg bg-muted/50 text-xs text-muted-foreground">
                <p className="mb-1"><strong>RC Auto:</strong> obbligatoria e inclusa nel prezzo base.</p>
                <p><strong>Cauzione:</strong> 500€ (blocco su carta, rilascio a riconsegna).</p>
              </div>
              {extraNonDisponibile && (
                <p role="alert" className="mt-3 text-sm text-destructive">
                  Non puoi confermare finché il prezzo dell'opzione selezionata non è disponibile. Deselezionala per proseguire.
                </p>
              )}

              <button
                type="submit"
                form="prenotazione-form"
                disabled={submitting || !formData.nome_guidatore.trim() || !formData.email_guidatore.trim() || extraNonDisponibile}
                className="w-full h-12 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60 flex items-center justify-center gap-2"
              >
                {submitting ? <Loader2 className="h-5 w-5 animate-spin" /> : <> <Sparkles className="h-5 w-5" /> Conferma e paga </>}
              </button>
            </div>

            {/* Security Badges */}
            <div className="rounded-2xl border bg-card p-5 shadow-card">
              <h4 className="font-semibold mb-3 flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-primary" /> Pagamento sicuro</h4>
              <div className="flex flex-wrap gap-3">
                <span className="flex items-center gap-1.5 text-sm text-muted-foreground"><CreditCard className="h-4 w-4" /> Carta / Bonifico</span>
                <span className="flex items-center gap-1.5 text-sm text-muted-foreground"><ShieldCheck className="h-4 w-4" /> SSL 256-bit</span>
                <span className="flex items-center gap-1.5 text-sm text-muted-foreground"><CheckCircle className="h-4 w-4" /> Conferma immediata</span>
              </div>
            </div>
          </aside>
        </div>
      </main>
    </div>
  );
}