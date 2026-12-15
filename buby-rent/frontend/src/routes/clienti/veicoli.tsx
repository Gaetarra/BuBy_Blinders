import { createFileRoute, useNavigate, useSearch } from "@tanstack/react-router";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { CalendarClock, Car, ChevronLeft, Loader2, Search, Truck, Bike, AlertCircle, Sparkles, type LucideIcon } from "lucide-react";
import { getVeicoliDisponibili, getPrevisioneMigliorPrezzo, type VeicoloDisponibile, type PrevisionePrezzo } from "@/lib/api";
import { readSession, clearSession, type Session } from "@/lib/session";
import { nomeVeicolo, specificheVeicolo, TIPO, TIPI_VEICOLO, STATO_VEICOLO, SEDE_LABELS } from "@/lib/labels";
import {
  ORA_RICONSEGNA_DEFAULT,
  ORA_RITIRO_DEFAULT,
  componiIsoPeriodo,
  dataLocaleOggi,
  estraiDataOra,
  validaPeriodoRicerca,
} from "@/lib/utils";
import { Logo } from "../index";
import { FotoVeicolo } from "@/components/FotoVeicolo";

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
  validateSearch: (search: Record<string, unknown>) => {
    const tipo = search["tipo"] ? String(search["tipo"]) : undefined;
    return {
      sede_id: search["sede_id"] ? Number(search["sede_id"]) : undefined,
      da: search["da"] ? String(search["da"]) : undefined,
      a: search["a"] ? String(search["a"]) : undefined,
      tipo: tipo && (TIPI_VEICOLO as readonly string[]).includes(tipo) ? tipo : undefined,
    };
  },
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

const OPZIONI_FILTRO_TIPO = [
  { valore: "", label: "Tutte" },
  ...TIPI_VEICOLO.map((t) => ({ valore: t, label: TIPO_LABELS[t] ?? t })),
];

function VeicoliPage() {
  const navigate = useNavigate({ from: "/clienti/veicoli" });
  const search = useSearch({ from: "/clienti/veicoli" });
  const [session, setSession] = useState<Session | null>(null);
  const [veicoli, setVeicoli] = useState<VeicoloDisponibile[]>([]);
  const [loading, setLoading] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [previsioniPerTipo, setPrevisioniPerTipo] = useState<Record<string, PrevisionePrezzo>>({});
  const [oraDaFallback, setOraDaFallback] = useState<string>(() => estraiDataOra(search.da, ORA_RITIRO_DEFAULT).ora);
  const [oraAFallback, setOraAFallback] = useState<string>(() => estraiDataOra(search.a, ORA_RICONSEGNA_DEFAULT).ora);
  const [searchTick, setSearchTick] = useState(0);

  const filtroTipo = search.tipo ?? "";
  const daParti = estraiDataOra(search.da, oraDaFallback);
  const aParti = estraiDataOra(search.a, oraAFallback);
  const daIso = componiIsoPeriodo(daParti.data, daParti.ora);
  const aIso = componiIsoPeriodo(aParti.data, aParti.ora);

  useEffect(() => {
    const s = readSession();
    if (!s) navigate({ to: "/clienti/login" });
    else setSession(s);
  }, [navigate]);

  // Ricerca automatica reattiva al cambio sede, date o orari (e al ritorno con parametri URL)
  useEffect(() => {
    if (!session) return;
    if (!search.sede_id || !daIso || !aIso) {
      setVeicoli([]);
      setPrevisioniPerTipo({});
      setHasSearched(false);
      setLoading(false);
      setError(null);
      return;
    }

    const errorePeriodo = validaPeriodoRicerca(daIso, aIso);
    if (errorePeriodo) {
      setVeicoli([]);
      setPrevisioniPerTipo({});
      setHasSearched(false);
      setLoading(false);
      setError(errorePeriodo);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setVeicoli([]);
    setPrevisioniPerTipo({});

    getVeicoliDisponibili(
      session.token,
      { sede_id: search.sede_id, da: daIso, a: aIso },
      controller.signal,
    )
      .then((data) => {
        if (controller.signal.aborted) return;
        setVeicoli(data);
        setHasSearched(true);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Errore durante la ricerca");
        setVeicoli([]);
        setHasSearched(true);
        setLoading(false);
      });

    return () => controller.abort();
  }, [session, search.sede_id, daIso, aIso, searchTick]);

  // Carica al massimo una previsione per categoria presente nei risultati correnti
  useEffect(() => {
    if (!session || !search.sede_id || !daIso || !aIso || veicoli.length === 0) return;
    const tipiUnici = Array.from(new Set(veicoli.map((v) => v.tipo)));
    const controller = new AbortController();

    tipiUnici.forEach(async (tipo) => {
      try {
        const prev = await getPrevisioneMigliorPrezzo(
          session.token,
          {
            sede_id: search.sede_id!,
            veicolo_tipo: tipo,
            data_inizio: daIso,
            data_fine: aIso,
          },
          controller.signal,
        );
        if (!controller.signal.aborted && prev) {
          setPrevisioniPerTipo((correnti) => ({ ...correnti, [tipo]: prev }));
        }
      } catch {
        // Ignora errori o annullamenti sulle singole previsioni
      }
    });

    return () => controller.abort();
  }, [session, search.sede_id, daIso, aIso, veicoli]);

  function aggiornaDataRitiro(nuovaData: string) {
    navigate({
      replace: true,
      search: { ...search, da: componiIsoPeriodo(nuovaData, daParti.ora) },
    });
  }

  function aggiornaOraRitiro(nuovaOra: string) {
    setOraDaFallback(nuovaOra || ORA_RITIRO_DEFAULT);
    if (daParti.data) {
      navigate({
        replace: true,
        search: { ...search, da: componiIsoPeriodo(daParti.data, nuovaOra || ORA_RITIRO_DEFAULT) },
      });
    }
  }

  function aggiornaDataRiconsegna(nuovaData: string) {
    navigate({
      replace: true,
      search: { ...search, a: componiIsoPeriodo(nuovaData, aParti.ora) },
    });
  }

  function aggiornaOraRiconsegna(nuovaOra: string) {
    setOraAFallback(nuovaOra || ORA_RICONSEGNA_DEFAULT);
    if (aParti.data) {
      navigate({
        replace: true,
        search: { ...search, a: componiIsoPeriodo(aParti.data, nuovaOra || ORA_RICONSEGNA_DEFAULT) },
      });
    }
  }

  function aggiornaCategoria(nuovoTipo: string) {
    if (nuovoTipo === filtroTipo) return;
    navigate({
      replace: true,
      search: { ...search, tipo: nuovoTipo || undefined },
    });
  }

  function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (!session) return;
    if (!search.sede_id || !daIso || !aIso) {
      setError("Seleziona sede, data e ora di ritiro e riconsegna");
      return;
    }
    const errorePeriodo = validaPeriodoRicerca(daIso, aIso);
    if (errorePeriodo) {
      setError(errorePeriodo);
      return;
    }
    setSearchTick((tick) => tick + 1);
  }

  function goToPrenotazione(veicolo: VeicoloDisponibile) {
    navigate({
      to: "/clienti/prenotazione",
      search: {
        veicolo_id: veicolo.id,
        sede_id: search.sede_id,
        da: daIso,
        a: aIso,
      },
    });
  }

  function formatPrice(price?: number) {
    if (!price) return "Da definire";
    return new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" }).format(price);
  }

  function getPriceForVehicle(v: VeicoloDisponibile): number | undefined {
    const prev = previsioniPerTipo[v.tipo];
    if (prev?.prezzo_giornaliero_previsto) return prev.prezzo_giornaliero_previsto;
    if (v.prezzo_giornaliero) return v.prezzo_giornaliero;
    return undefined;
  }

  function getWeeklyPriceForVehicle(v: VeicoloDisponibile): number | undefined {
    const prev = previsioniPerTipo[v.tipo];
    if (prev?.prezzo_settimanale_previsto) return prev.prezzo_settimanale_previsto;
    if (v.prezzo_settimanale) return v.prezzo_settimanale;
    return undefined;
  }

  const veicoliFiltrati = useMemo(() => {
    if (!filtroTipo) return veicoli;
    return veicoli.filter((v) => v.tipo === filtroTipo);
  }, [veicoli, filtroTipo]);

  const today = dataLocaleOggi();
  const badgeDisponibile = STATO_VEICOLO["disponibile"] ?? { label: "Disponibile", tone: "bg-success/12 text-success" };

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

        {error && (
          <div role="alert" className="mb-6 rounded-xl border border-destructive/30 bg-destructive/8 p-4 text-sm text-destructive flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" /> {error}
          </div>
        )}

        <section className="mb-8">
          <form onSubmit={handleSearch} className="rounded-2xl border bg-card p-5 shadow-card grid gap-4 md:grid-cols-2 lg:grid-cols-4 lg:items-end">
            <div>
              <label htmlFor="ricerca-sede" className="block text-sm font-medium mb-1.5">Sede <span className="text-destructive">*</span></label>
              <select
                id="ricerca-sede"
                value={search.sede_id ?? ""}
                onChange={(e) => navigate({ replace: true, search: { ...search, sede_id: e.target.value ? Number(e.target.value) : undefined } })}
                required
                className="h-11 w-full rounded-lg border bg-background px-3 py-2 text-sm"
              >
                <option value="">Seleziona una sede</option>
                {Object.entries(SEDE_LABELS).map(([id, nome]) => (
                  <option key={id} value={id}>{nome}</option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="ricerca-data-ritiro" className="block text-sm font-medium mb-1.5">Ritiro <span className="text-destructive">*</span></label>
              <div className="grid grid-cols-[1fr_6.5rem] gap-2">
                <input
                  id="ricerca-data-ritiro"
                  type="date"
                  min={today}
                  value={daParti.data}
                  onChange={(e) => aggiornaDataRitiro(e.target.value)}
                  required
                  className="h-11 w-full rounded-lg border bg-background px-3 py-2 text-sm"
                />
                <input
                  aria-label="Ora ritiro"
                  type="time"
                  value={daParti.ora}
                  onChange={(e) => aggiornaOraRitiro(e.target.value)}
                  required
                  className="h-11 w-full rounded-lg border bg-background px-2.5 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label htmlFor="ricerca-data-riconsegna" className="block text-sm font-medium mb-1.5">Riconsegna <span className="text-destructive">*</span></label>
              <div className="grid grid-cols-[1fr_6.5rem] gap-2">
                <input
                  id="ricerca-data-riconsegna"
                  type="date"
                  min={daParti.data || today}
                  value={aParti.data}
                  onChange={(e) => aggiornaDataRiconsegna(e.target.value)}
                  required
                  className="h-11 w-full rounded-lg border bg-background px-3 py-2 text-sm"
                />
                <input
                  aria-label="Ora riconsegna"
                  type="time"
                  value={aParti.ora}
                  onChange={(e) => aggiornaOraRiconsegna(e.target.value)}
                  required
                  className="h-11 w-full rounded-lg border bg-background px-2.5 py-2 text-sm"
                />
              </div>
            </div>

            <div className="grid grid-cols-[1fr_auto] gap-2 items-end">
              <div>
                <label htmlFor="ricerca-categoria" className="block text-sm font-medium mb-1.5">Categoria</label>
                <select
                  id="ricerca-categoria"
                  value={filtroTipo}
                  onChange={(e) => aggiornaCategoria(e.target.value)}
                  className="h-11 w-full rounded-lg border bg-background px-3 py-2 text-sm"
                >
                  <option value="">Tutte le categorie</option>
                  <option value="auto">Auto</option>
                  <option value="furgone">Furgone</option>
                  <option value="ebike">E-bike</option>
                </select>
              </div>

              <button type="submit" disabled={loading} className="h-11 px-4 flex items-center justify-center gap-2 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60">
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <> <Search className="h-4 w-4" /> Cerca veicoli </>}
              </button>
            </div>
          </form>
        </section>

        {loading && (
          <div className="rounded-2xl border bg-card p-12 text-center">
            <Loader2 className="h-10 w-10 mx-auto text-primary animate-spin mb-4" />
            <h3 className="text-lg font-semibold mb-1">Verifica disponibilità in corso...</h3>
            <p className="text-sm text-muted-foreground">Controllo dei veicoli liberi nel periodo selezionato.</p>
          </div>
        )}

        {!loading && veicoli.length > 0 && (
          <section>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-2xl font-semibold">{veicoliFiltrati.length} veicol{veicoliFiltrati.length === 1 ? "o" : "i"} disponibil{veicoliFiltrati.length === 1 ? "e" : "i"}</h2>
              <div className="flex flex-wrap gap-2" role="group" aria-label="Filtra per categoria">
                {OPZIONI_FILTRO_TIPO.map(({ valore, label }) => {
                  const attivo = filtroTipo === valore;
                  return (
                    <button
                      key={valore || "tutte"}
                      type="button"
                      aria-pressed={attivo}
                      onClick={() => aggiornaCategoria(valore)}
                      className={`px-3 py-1.5 rounded-lg text-sm font-medium transition ${attivo ? "bg-primary text-primary-foreground" : "bg-muted hover:bg-muted/80"}`}
                    >
                      {label}
                    </button>
                  );
                })}
              </div>
            </div>

            {veicoliFiltrati.length > 0 ? (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {veicoliFiltrati.map((v) => {
                  const dailyPrice = getPriceForVehicle(v);
                  const weeklyPrice = getWeeklyPriceForVehicle(v);
                  const Icon = getTipoIcon(v.tipo);
                  const nome = nomeVeicolo(v);
                  const specs = specificheVeicolo(v);

                  return (
                    <article key={v.id} className="relative rounded-2xl border bg-card p-4 shadow-card hover:shadow-lg transition flex flex-col">
                      <FotoVeicolo veicolo={v} alt={nome || v.targa} />
                      <div className="flex items-start justify-between gap-2 mb-2">
                        <div className="flex items-start gap-2 min-w-0">
                          <Icon className="h-5 w-5 text-primary shrink-0 mt-0.5" />
                          <div className="min-w-0">
                            <div className="font-display font-semibold text-base truncate">{nome || v.targa}</div>
                            {nome && <div className="text-xs text-muted-foreground">{v.targa}</div>}
                          </div>
                        </div>
                        <span className={`rounded-full px-2 py-0.5 text-xs font-semibold shrink-0 ${badgeDisponibile.tone}`}>
                          {badgeDisponibile.label}
                        </span>
                      </div>

                      <div className="mb-2 text-sm text-muted-foreground flex flex-wrap items-center gap-2">
                        <span className="rounded-full bg-secondary/10 px-2 py-0.5 text-xs font-semibold text-secondary">{v.tipologia ?? TIPO_LABELS[v.tipo] ?? TIPO[v.tipo] ?? v.tipo}</span>
                        <span>{SEDE_LABELS[v.sede_id] ?? `Sede ${v.sede_id}`}</span>
                      </div>

                      <div className="mb-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                        {specs && <span>{specs}</span>}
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
                          type="button"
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
            ) : (
              <div className="rounded-2xl border bg-card p-12 text-center">
                <Search className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
                <h3 className="text-xl font-semibold mb-2">Nessun veicolo disponibile</h3>
                <p className="text-muted-foreground mb-6">Nessun veicolo disponibile per la categoria selezionata nel periodo scelto.</p>
                <button type="button" onClick={() => aggiornaCategoria("")} className="px-4 py-2 rounded-lg border text-sm font-medium hover:bg-accent">
                  Mostra tutte le categorie
                </button>
              </div>
            )}
          </section>
        )}

        {!loading && hasSearched && !error && veicoli.length === 0 && (
          <div className="rounded-2xl border bg-card p-12 text-center">
            <Search className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
            <h3 className="text-xl font-semibold mb-2">Nessun veicolo disponibile</h3>
            <p className="text-muted-foreground mb-6">Prova a modificare i filtri: cambia sede, date, orari o categoria.</p>
          </div>
        )}

        {!loading && !hasSearched && !error && (
          <div className="rounded-2xl border bg-card p-12 text-center">
            <Car className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
            <h3 className="text-xl font-semibold mb-2">Cerca il tuo veicolo</h3>
            <p className="text-muted-foreground">Seleziona sede, date e orari sopra per vedere i veicoli disponibili.</p>
          </div>
        )}
      </main>
    </div>
  );
}