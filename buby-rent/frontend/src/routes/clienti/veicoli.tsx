import { createFileRoute, useNavigate, useSearch } from "@tanstack/react-router";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Calendar, CalendarClock, Car, ChevronLeft, ChevronRight, Filter, Loader2, Search, Truck, Bike, AlertCircle, CheckCircle, Sparkles, type LucideIcon } from "lucide-react";
import { getVeicoliDisponibili, getPrevisioneMigliorPrezzo, type VeicoloDisponibile, type PrevisionePrezzo } from "@/lib/api";
import { readSession, clearSession, type Session } from "@/lib/session";
import { TIPO, STATO_VEICOLO } from "@/lib/labels";
import { useSedi } from "@/hooks/use-sedi";
import { nomeVeicolo } from "@/lib/veicoli";
import { Logo } from "../index";

export const Route = createFileRoute("/clienti/veicoli")({
  head: () => ({
    meta: [
      { title: "Scegli il tuo veicolo · Buby Rent" },
      { name: "description", content: "Cerca e prenota auto, furgoni ed e-bike disponibili nelle sedi Buby Rent. Prezzi competitivi calcolati con modelli predittivi." },
      { property: "og:title", content: "Scegli il tuo veicolo · Buby Rent" },
      { property: "og:description", content: "Prenota il veicolo giusto per le tue esigenze." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  validateSearch: (search: Record<string, unknown>) => ({
    sede_id: search["sede_id"] ? Number(search["sede_id"]) : undefined,
    da: search["da"] ? String(search["da"]) : undefined,
    a: search["a"] ? String(search["a"]) : undefined,
    tipo: search["tipo"] ? String(search["tipo"]) : undefined,
  }),
  component: VeicoliPage,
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

function VeicoliPage() {
  const navigate = useNavigate({ from: "/clienti/veicoli" });
  const search = useSearch({ from: "/clienti/veicoli" });
  const [session, setSession] = useState<Session | null>(null);
  const { sedi, nomeSede, error: erroreSedi, isPending: caricamentoSedi } = useSedi(session?.token);
  const [veicoli, setVeicoli] = useState<VeicoloDisponibile[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [previsioni, setPrevisioni] = useState<Record<number, PrevisionePrezzo>>({});
  const [filtroTipo, setFiltroTipo] = useState<string>("");

  useEffect(() => {
    const s = readSession();
    if (!s) navigate({ to: "/clienti/login" });
    else setSession(s);
  }, [navigate]);

  // Load prices for each vehicle when veicoli change
  useEffect(() => {
    if (!session || veicoli.length === 0) return;
    const params = search;
    if (!params.da || !params.a) return;

    veicoli.forEach(async (v) => {
      try {
        const prev = await getPrevisioneMigliorPrezzo(session!.token, {
          sede_id: params.sede_id!,
          veicolo_tipo: v.tipo,
          data_inizio: params.da!,
          data_fine: params.a!,
        });
        if (prev) setPrevisioni((p) => ({ ...p, [v.id]: prev }));
      } catch {
        // Silently fail for individual predictions
      }
    });
  }, [session, veicoli, search]);

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (!session) return;
    if (!search.sede_id || !sedi.some((sede) => sede.id === search.sede_id) || !search.da || !search.a) {
      setError("Seleziona sede, data ritiro e data riconsegna");
      return;
    }
    const da = new Date(search.da);
    const a = new Date(search.a);
    if (a <= da) {
      setError("La data di riconsegna deve essere successiva al ritiro");
      return;
    }
    if (da < new Date(new Date().setHours(0, 0, 0, 0))) {
      setError("La data di ritiro non può essere nel passato");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const data = await getVeicoliDisponibili(session.token, {
        sede_id: search.sede_id,
        da: search.da,
        a: search.a,
        ...(filtroTipo ? { tipo: filtroTipo } : {}),
      });
      setVeicoli(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Errore durante la ricerca");
      setVeicoli([]);
    } finally {
      setLoading(false);
    }
  }

  function goToPrenotazione(veicolo: VeicoloDisponibile) {
    navigate({
      to: "/clienti/prenotazione",
      search: {
        veicolo_id: veicolo.id,
        sede_id: search.sede_id,
        da: search.da,
        a: search.a,
      },
    });
  }

  function formatDate(d: string) {
    return new Date(d).toLocaleDateString("it-IT", { weekday: "short", day: "2-digit", month: "short" });
  }

  function formatPrice(price?: number) {
    if (!price) return "Da definire";
    return new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" }).format(price);
  }

  function getPriceForVehicle(v: VeicoloDisponibile): number | undefined {
    const prev = previsioni[v.id];
    if (prev?.prezzo_giornaliero_previsto) return prev.prezzo_giornaliero_previsto;
    if (v.prezzo_giornaliero) return v.prezzo_giornaliero;
    return undefined;
  }

  function getWeeklyPriceForVehicle(v: VeicoloDisponibile): number | undefined {
    const prev = previsioni[v.id];
    if (prev?.prezzo_settimanale_previsto) return prev.prezzo_settimanale_previsto;
    if (v.prezzo_settimanale) return v.prezzo_settimanale;
    return undefined;
  }

  const veicoliFiltrati = useMemo(() => {
    if (!filtroTipo) return veicoli;
    return veicoli.filter((v) => v.tipo === filtroTipo);
  }, [veicoli, filtroTipo]);

  const today = new Date().toISOString().split("T")[0];
  const tomorrow = new Date(Date.now() + 86400000).toISOString().split("T")[0];

  if (!session) return null;

  return (
    <div className="flex min-h-screen bg-background">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-brand-deep p-5 text-brand-deep-foreground md:flex">
        <div className="flex items-center gap-3 px-2"><Logo /><span className="font-display text-lg font-semibold">Buby Rent</span></div>
        <nav className="mt-10 space-y-1 text-sm">
          <a href="/clienti/veicoli" className="flex items-center gap-3 rounded-lg bg-gradient-brand font-semibold shadow-glow px-3 py-2.5 transition">
            <Car className="h-4 w-4" /> Cerca veicoli
          </a>
          <a href="/clienti/prenotazioni" className="flex items-center gap-3 rounded-lg px-3 py-2.5 transition opacity-70 hover:bg-brand-deep-foreground/10 hover:opacity-100">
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
            <p className="text-sm text-muted-foreground">{new Date().toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" })}</p>
            <h1 className="text-3xl font-semibold">Scegli il tuo veicolo</h1>
          </div>
          <div className="flex items-center gap-3">
            <span className="rounded-full bg-secondary/10 px-3 py-1 text-xs font-semibold text-secondary">
              {session.user.email}
            </span>
            <button onClick={() => { clearSession(); navigate({ to: "/clienti/login" }); }} className="rounded-lg border px-3 py-2 text-sm md:hidden">Esci</button>
          </div>
        </header>

        {(error || erroreSedi) && (
          <div className="mb-6 rounded-xl border border-destructive/30 bg-destructive/8 p-4 text-sm text-destructive flex items-center gap-2">
            <AlertCircle className="h-4 w-4" /> {error || "Impossibile caricare le sedi. Riprova aggiornando la pagina."}
          </div>
        )}

        <section className="mb-8">
          <form onSubmit={handleSearch} className="rounded-2xl border bg-card p-5 shadow-card space-y-4 md:grid md:grid-cols-[1fr_1fr_1fr_auto] md:items-end md:space-y-0">
            <div>
              <label className="block text-sm font-medium mb-1.5">Sede <span className="text-destructive">*</span></label>
              <select
                disabled={caricamentoSedi || Boolean(erroreSedi)}
                value={search.sede_id ?? ""}
                onChange={(e) => navigate({ search: { ...search, sede_id: e.target.value ? Number(e.target.value) : undefined } })}
                required
                className="h-11 w-full rounded-lg border bg-background px-3 py-2 text-sm"
              >
                <option value="">{caricamentoSedi ? "Caricamento sedi…" : "Seleziona una sede"}</option>
                {sedi.map((sede) => (
                  <option key={sede.id} value={sede.id}>{sede.nome}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium mb-1.5">Data ritiro <span className="text-destructive">*</span></label>
              <input
                type="date"
                min={today}
                value={search.da ?? ""}
                onChange={(e) => navigate({ search: { ...search, da: e.target.value } })}
                required
                className="h-11 w-full rounded-lg border bg-background px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-1.5">Data riconsegna <span className="text-destructive">*</span></label>
              <input
                type="date"
                min={search.da || today}
                value={search.a ?? ""}
                onChange={(e) => navigate({ search: { ...search, a: e.target.value } })}
                required
                className="h-11 w-full rounded-lg border bg-background px-3 py-2 text-sm"
              />
            </div>

            <div className="md:col-span-1">
              <label className="block text-sm font-medium mb-1.5">Categoria</label>
              <select
                value={filtroTipo}
                onChange={(e) => setFiltroTipo(e.target.value)}
                className="h-11 w-full rounded-lg border bg-background px-3 py-2 text-sm"
              >
                <option value="">Tutte le categorie</option>
                <option value="auto">Auto</option>
                <option value="furgone">Furgone</option>
                <option value="ebike">E-bike</option>
              </select>
            </div>

            <button type="submit" disabled={loading} className="h-11 w-full md:w-auto md:col-start-4 md:col-end-5 flex items-center justify-center gap-2 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <> <Search className="h-4 w-4" /> Cerca veicoli </>}
            </button>
          </form>
        </section>

        {veicoliFiltrati.length > 0 && (
          <section>
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-2xl font-semibold">{veicoliFiltrati.length} veicol{veicoliFiltrati.length === 1 ? "o" : "i"} disponibil{veicoliFiltrati.length === 1 ? "e" : "i"}</h2>
              <div className="flex gap-2">
                {["auto", "furgone", "ebike"].map((t) => (
                  <button
                    key={t}
                    onClick={() => setFiltroTipo(filtroTipo === t ? "" : t)}
                    className={`px-3 py-1.5 rounded-lg text-sm font-medium transition ${filtroTipo === t ? "bg-primary text-primary-foreground" : "bg-muted hover:bg-muted/80"}`}
                  >
                    {TIPO_LABELS[t]}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {veicoliFiltrati.map((v) => {
                const dailyPrice = getPriceForVehicle(v);
                const weeklyPrice = getWeeklyPriceForVehicle(v);
                const Icon = getTipoIcon(v.tipo);
                const stato = STATO_VEICOLO[v.stato] ?? { label: v.stato, tone: "bg-muted" };

                return (
                  <article key={v.id} className="relative rounded-2xl border bg-card p-4 shadow-card hover:shadow-lg transition flex flex-col">
                    <div className="flex items-start justify-between gap-2 mb-3">
                      <div className="flex min-w-0 items-start gap-2">
                        <Icon className="mt-0.5 h-5 w-5 shrink-0 text-primary" />
                        <span className="min-w-0 break-words font-display font-semibold text-lg leading-snug">{nomeVeicolo(v)}</span>
                      </div>
                      <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold ${stato.tone}`}>{stato.label}</span>
                    </div>

                    <div className="mb-3 text-sm text-muted-foreground flex items-center gap-2">
                      <span className="rounded-full bg-secondary/10 px-2 py-0.5 text-xs font-semibold text-secondary">{TIPO_LABELS[v.tipo]}</span>
                      <span>{nomeSede(v.sede_id)}</span>
                    </div>

                    <div className="mb-4 flex items-center gap-4 text-xs text-muted-foreground">
                      <span className="flex items-center gap-1"><Car className="h-3 w-3" /> {v.km.toLocaleString("it-IT")} km</span>
                    </div>

                    <div className="mt-auto pt-3 border-t flex flex-col gap-2">
                      <div className="grid grid-cols-2 gap-3">
                        <div className="rounded-lg bg-muted/50 p-3 text-center">
                          <div className="text-xs text-muted-foreground">Giornaliero</div>
                          <div className="font-display font-semibold text-lg">{formatPrice(dailyPrice)}</div>
                          <div className="text-xs text-muted-foreground">/ giorno</div>
                        </div>
                        <div className="rounded-lg bg-muted/50 p-3 text-center">
                          <div className="text-xs text-muted-foreground">Settimanale</div>
                          <div className="font-display font-semibold text-lg">{formatPrice(weeklyPrice)}</div>
                          <div className="text-xs text-muted-foreground">/ 7 giorni</div>
                        </div>
                      </div>

                      <button
                        onClick={() => goToPrenotazione(v)}
                        className="w-full h-11 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 flex items-center justify-center gap-2"
                      >
                        <Sparkles className="h-4 w-4" /> Prenota ora
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          </section>
        )}

        {veicoliFiltrati.length === 0 && !loading && search.sede_id && search.da && search.a && (
          <div className="rounded-2xl border bg-card p-12 text-center">
            <Search className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
            <h3 className="text-xl font-semibold mb-2">Nessun veicolo disponibile</h3>
            <p className="text-muted-foreground mb-6">Prova a modificare i filtri: cambia sede, date o categoria.</p>
            <button onClick={() => setFiltroTipo("")} className="px-4 py-2 rounded-lg border text-sm font-medium hover:bg-accent">
              Mostra tutte le categorie
            </button>
          </div>
        )}

        {veicoliFiltrati.length === 0 && !loading && (!search.sede_id || !search.da || !search.a) && (
          <div className="rounded-2xl border bg-card p-12 text-center">
            <Car className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
            <h3 className="text-xl font-semibold mb-2">Cerca il tuo veicolo</h3>
            <p className="text-muted-foreground">Compila il modulo sopra per vedere i veicoli disponibili.</p>
          </div>
        )}
      </main>
    </div>
  );
}
