import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, CalendarClock, Car, ClipboardCheck, Euro, LayoutDashboard, LogOut, Search, ShieldCheck, Star, Trash2, Truck, UserPlus, Users, Wrench } from "lucide-react";
import { aggiornaUtente, checkinPrenotazione, checkoutPrenotazione, createUtente, eliminaUtente, getDashboardFlotta, getFermi, getMe, getSedi, getKpiDaiRiepilogo, getPrevisioniDomanda, getUtenti, mfaDisable, mfaEnable, mfaSetup, setStatoVeicolo, uploadFoto, type DashboardFlotta, type FermoVeicolo, type IspezioneIn, type KpiRiepilogoSede, type MfaSetup, type PrenotazioneOut, type PrevisioneDomanda, type Sede, type UtenteAdminOut } from "@/lib/api";
import { clearSession, readSession, type Session } from "@/lib/session";
import { demoDomanda, demoFermi, demoFlotta, demoKpiRiepilogo, SEDI } from "@/lib/demo";
import { nomeVeicolo, RUOLO, specificheVeicolo, STATO_PREN, STATO_VEICOLO, TIPO } from "@/lib/labels";
import { Logo } from "./index";

export const Route = createFileRoute("/dashboard")({
  head: () => ({
    meta: [
      { title: "Dashboard flotta · Buby Rent" },
      { name: "description", content: "Stato della flotta, prenotazioni, fermi e domanda per sede di Buby Rent." },
      { property: "og:title", content: "Dashboard flotta · Buby Rent" },
      { property: "og:description", content: "Flotta, prenotazioni e fermi di tutte le sedi Buby Rent." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: Dashboard,
});

const CHART = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)", "var(--chart-5)", "var(--chart-6)"];
const fmt = (d: string) => new Date(d).toLocaleString("it-IT", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

function Dashboard() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [session, setSession] = useState<Session | null>(null);
  const [filtro, setFiltro] = useState("");
  const [sedeSelezionata, setSedeSelezionata] = useState<number | null>(null);

  useEffect(() => {
    const s = readSession();
    if (!s) navigate({ to: "/" });
    else setSession(s);
  }, [navigate]);

  const sedi = useQuery<Sede[]>({
    queryKey: ["sedi", session?.token],
    enabled: !!session && !session.demo,
    queryFn: () => getSedi(session!.token),
  });

  // Pre-imposta per admin la prima sede restituita dal server
  useEffect(() => {
    if (session?.user.ruolo === "admin" && sedi.data && sedi.data.length > 0 && sedeSelezionata === null) {
      const prima = sedi.data[0];
      if (prima) setSedeSelezionata(prima.id);
    }
  }, [session, sedi.data, sedeSelezionata]);

  const sedeEffettiva = session?.user.ruolo === "operatore" ? session.user.sede_id : sedeSelezionata;
  const adminAttendeSede = session?.user.ruolo === "admin" && sedeEffettiva === null;

  const nomiSedi = useMemo(() => {
    const mappa = new Map<number, string>();
    sedi.data?.forEach((s) => mappa.set(s.id, s.nome));
    return mappa;
  }, [sedi.data]);
  const sede = (id: number | null) =>
    id == null ? "Tutte le sedi" : nomiSedi.get(id) ?? SEDI[id] ?? `Sede ${id}`;

  const flotta = useQuery<DashboardFlotta>({
    queryKey: ["flotta", session?.token, sedeEffettiva],
    enabled: !!session && !adminAttendeSede,
    queryFn: () => (session!.demo ? Promise.resolve(demoFlotta) : getDashboardFlotta(session!.token, sedeEffettiva)),
  });
  const fermi = useQuery<FermoVeicolo[]>({
    queryKey: ["fermi", session?.token, sedeEffettiva],
    enabled: !!session && !adminAttendeSede,
    queryFn: () => (session!.demo ? Promise.resolve(demoFermi) : getFermi(session!.token, sedeEffettiva)),
  });

  // Analytics DAI: KPI mensili per sede + previsioni di domanda
  const puoVedereKpiTutte = !!session && (session.user.ruolo === "admin" || session.user.ruolo === "ceo");
  const kpiRiepilogo = useQuery<KpiRiepilogoSede[]>({
    queryKey: ["kpi-dai-riepilogo", session?.token],
    enabled: puoVedereKpiTutte,
    queryFn: () =>
      session!.demo ? Promise.resolve(demoKpiRiepilogo) : getKpiDaiRiepilogo(session!.token),
  });
  const previsioni = useQuery<PrevisioneDomanda[]>({
    queryKey: ["previsioni-domanda", session?.token, sedeEffettiva],
    enabled: !!session && !session.demo && !adminAttendeSede,
    queryFn: () => getPrevisioniDomanda(session!.token, sedeEffettiva ?? undefined, 8),
  });
  const cambiaStato = useMutation({
    mutationFn: ({ id, stato }: { id: number; stato: string }) => {
      if (session!.demo) {
        const v = demoFlotta.veicoli.find((x) => x.id === id)!;
        v.stato = stato;
        return Promise.resolve(v);
      }
      return setStatoVeicolo(session!.token, id, stato);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["flotta"] }),
  });

  useEffect(() => {
    const err = flotta.error as { status?: number } | null;
    if (err?.status === 401) { clearSession(); navigate({ to: "/" }); }
  }, [flotta.error, navigate]);

  // --- Sicurezza account: MFA TOTP per personale (backlog §9.7) ---
  const isStaffMfa = !!session && ["operatore", "admin", "ceo"].includes(session.user.ruolo);
  const security = useQuery({
    queryKey: ["security", session?.token],
    enabled: isStaffMfa && !session?.demo,
    queryFn: () => getMe(session!.token),
  });
  const [mfaSetupData, setMfaSetupData] = useState<MfaSetup | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [mfaPassword, setMfaPassword] = useState("");
  const [mfaRecovery, setMfaRecovery] = useState<string[] | null>(null);
  const [mfaError, setMfaError] = useState<string | null>(null);
  const setupMut = useMutation({
    mutationFn: () => mfaSetup(session!.token),
    onSuccess: (d) => { setMfaSetupData(d); setMfaError(null); },
    onError: (e: Error) => setMfaError(e.message),
  });
  const enableMut = useMutation({
    mutationFn: (code: string) => mfaEnable(session!.token, code),
    onSuccess: (d) => {
      setMfaRecovery(d.recovery_codes);
      setMfaSetupData(null);
      setMfaCode("");
      setMfaError(null);
      qc.invalidateQueries({ queryKey: ["security"] });
    },
    onError: (e: Error) => setMfaError(e.message),
  });
  const disableMut = useMutation({
    mutationFn: (password: string) => mfaDisable(session!.token, password),
    onSuccess: () => { setMfaPassword(""); setMfaError(null); qc.invalidateQueries({ queryKey: ["security"] }); },
    onError: (e: Error) => setMfaError(e.message),
  });

  // --- Operatività sede: check-in/check-out con ispezione (backlog §9.5) ---
  const puoOperativita = !!session && ["operatore", "admin"].includes(session.user.ruolo);
  const prenotazioniOperative = (flotta.data?.prenotazioni ?? []).filter((p) =>
    ["richiesta", "confermata", "in_corso"].includes(p.stato));
  const [azione, setAzione] = useState<{ p: PrenotazioneOut; fase: "ritiro" | "riconsegna" } | null>(null);
  const [formIspezione, setFormIspezione] = useState({
    km: "", livello: "", fotoId: null as number | null, fotoNome: "", note: "", danni: false,
  });
  const [erroreIspezione, setErroreIspezione] = useState<string | null>(null);
  const veicoloAzione = azione ? flotta.data?.veicoli.find((v) => v.id === azione.p.veicolo_id) : undefined;
  const isEbikeAzione = veicoloAzione?.tipo === "ebike";

  function apriAzione(p: PrenotazioneOut, fase: "ritiro" | "riconsegna") {
    const v = flotta.data?.veicoli.find((x) => x.id === p.veicolo_id);
    setErroreIspezione(null);
    setFormIspezione({
      km: v ? String(v.km) : "", livello: "", fotoId: null, fotoNome: "", note: "", danni: false,
    });
    setAzione({ p, fase });
  }

  async function handleFotoIspezione(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !session) return;
    setErroreIspezione(null);
    try {
      const caricata = await uploadFoto(session.token, file);
      setFormIspezione((prev) => ({ ...prev, fotoId: caricata.id, fotoNome: caricata.nome_originale }));
    } catch (err) {
      setErroreIspezione(err instanceof Error ? err.message : "Upload foto non riuscito");
    }
  }

  const ispezioneMut = useMutation({
    mutationFn: async () => {
      if (!azione || !session) throw new Error("Azione non valida");
      const livello = formIspezione.livello === "" ? null : Number(formIspezione.livello);
      const payload: IspezioneIn = {
        km: formIspezione.km === "" ? null : Number(formIspezione.km),
        ...(isEbikeAzione ? { batteria: livello } : { carburante: livello }),
        foto_id: formIspezione.fotoId,
        note: formIspezione.note || null,
        danni_rilevati: azione.fase === "riconsegna" ? formIspezione.danni : false,
      };
      return azione.fase === "ritiro"
        ? checkinPrenotazione(session.token, azione.p.id, payload)
        : checkoutPrenotazione(session.token, azione.p.id, payload);
    },
    onSuccess: () => {
      setAzione(null);
      qc.invalidateQueries({ queryKey: ["flotta"] });
    },
    onError: (e: Error) => setErroreIspezione(e.message),
  });

  // --- Gestione utenti (solo admin): elenco, creazione operatori, cambio ruolo ---
  const daAdmin = session?.user.ruolo === "admin";
  const utenti = useQuery<UtenteAdminOut[]>({
    queryKey: ["utenti", session?.token],
    enabled: daAdmin && !session?.demo,
    queryFn: () => getUtenti(session!.token),
  });
  const [nuovoUtente, setNuovoUtente] = useState({ email: "", password: "", ruolo: "operatore", sede_id: "" as string });
  const [erroreUtente, setErroreUtente] = useState<string | null>(null);
  const invalidaUtenti = () => qc.invalidateQueries({ queryKey: ["utenti"] });
  const creaUtenteMut = useMutation({
    mutationFn: () => createUtente(session!.token, {
      email: nuovoUtente.email.trim(),
      password: nuovoUtente.password,
      ruolo: nuovoUtente.ruolo,
      sede_id: nuovoUtente.ruolo === "operatore" && nuovoUtente.sede_id ? Number(nuovoUtente.sede_id) : null,
    }),
    onSuccess: () => {
      setNuovoUtente({ email: "", password: "", ruolo: "operatore", sede_id: "" });
      setErroreUtente(null);
      invalidaUtenti();
    },
    onError: (e: Error) => setErroreUtente(e.message),
  });
  const cambiaRuoloMut = useMutation({
    mutationFn: ({ row, ruolo, sedeId }: { row: UtenteAdminOut; ruolo: string; sedeId: number | null }) =>
      aggiornaUtente(session!.token, row.id, { email: row.email, password: null, ruolo, sede_id: sedeId }),
    onSuccess: invalidaUtenti,
  });
  const eliminaMut = useMutation({
    mutationFn: (row: UtenteAdminOut) => eliminaUtente(session!.token, row.id),
    onSuccess: invalidaUtenti,
  });

  const data = flotta.data;
  const perStato = useMemo(() => {
    const c: Record<string, number> = {};
    data?.veicoli.forEach((v) => (c[v.stato] = (c[v.stato] ?? 0) + 1));
    return c;
  }, [data]);
  const veicoli = (data?.veicoli ?? []).filter((v) =>
    `${v.targa} ${nomeVeicolo(v)} ${v.tipologia ?? ""} ${v.alimentazione ?? ""} ${TIPO[v.tipo] ?? v.tipo} ${sede(v.sede_id)}`.toLowerCase().includes(filtro.toLowerCase()));
  const targa = (id: number) => data?.veicoli.find((v) => v.id === id)?.targa ?? `#${id}`;

  const tot = data?.veicoli.length ?? 0;
  const fermiCount = (perStato["in_manutenzione"] ?? 0) + (perStato["danneggiato"] ?? 0);
  const pie = Object.entries(perStato).map(([k, v]) => ({ name: STATO_VEICOLO[k]?.label ?? k, value: v }));

  // Previsioni domanda reali: raggruppa per settimana, una colonna per sede (somma tra tipi di veicolo)
  const domandaData = useMemo(() => {
    const perSettimana = new Map<string, Record<string, number | string>>();
    for (const p of previsioni.data ?? []) {
      const chiave = p.settimana_inizio.slice(0, 10);
      if (!perSettimana.has(chiave)) {
        perSettimana.set(chiave, { settimana: chiave });
      }
      const riga = perSettimana.get(chiave)!;
      const chiaveSede = `sede${p.sede_id}`;
      riga[chiaveSede] = ((riga[chiaveSede] as number | undefined) ?? 0) + p.noleggi_previsti;
    }
    return Array.from(perSettimana.values())
      .sort((a, b) => String(a["settimana"]).localeCompare(String(b["settimana"])))
      .map((r) => ({ ...r, label: new Date(String(r["settimana"])).toLocaleDateString("it-IT", { day: "2-digit", month: "short" }) }));
  }, [previsioni.data]);

  // Una serie per sede presente nelle previsioni
  const serieSedi = useMemo(() => {
    const ids = new Set<number>();
    (previsioni.data ?? []).forEach((p) => ids.add(p.sede_id));
    return Array.from(ids).sort((a, b) => a - b).map((id) => ({ id, chiave: `sede${id}`, nome: sede(id) }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [previsioni.data, nomiSedi]);

  if (!session) return null;

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-brand-deep p-5 text-brand-deep-foreground md:flex">
        <div className="flex items-center gap-3 px-2"><Logo /><span className="font-display text-lg font-semibold">Buby Rent</span></div>
        <nav className="mt-10 space-y-1 text-sm">
          {[...(session.user.ruolo === "admin"
            ? ([[LayoutDashboard, "Panoramica", true], [Car, "Flotta"], [Users, "Utenti"], [CalendarClock, "Prenotazioni"], [Wrench, "Manutenzioni"], [Truck, "Trasferimenti"]] as const)
            : ([[LayoutDashboard, "Panoramica", true], [Car, "Flotta"], [CalendarClock, "Prenotazioni"], [Wrench, "Manutenzioni"], [Truck, "Trasferimenti"]] as const))].map(([Icon, l, a]) => {
            const I = Icon as typeof Car;
            return (
              <a key={l as string} href={a ? "#" : `#${(l as string).toLowerCase()}`}
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 transition ${a ? "bg-gradient-brand font-semibold shadow-glow" : "opacity-70 hover:bg-brand-deep-foreground/10 hover:opacity-100"}`}>
                <I className="h-4 w-4" /> {l as string}
              </a>
            );
          })}
        </nav>
        <div className="mt-auto rounded-xl bg-brand-deep-foreground/8 p-4 text-sm">
          <div className="truncate font-semibold">{session.user.email}</div>
          <div className="opacity-60">{RUOLO[session.user.ruolo] ?? session.user.ruolo} · {sede(session.user.sede_id)}</div>
          <button onClick={() => { clearSession(); navigate({ to: "/" }); }}
            className="mt-3 flex items-center gap-2 text-primary hover:brightness-125"><LogOut className="h-4 w-4" /> Esci</button>
        </div>
      </aside>

      <main className="min-w-0 flex-1 px-6 py-8 lg:px-10">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm text-muted-foreground">{new Date().toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" })}</p>
            <h1 className="text-3xl font-semibold">Panoramica flotta</h1>
          </div>
          <div className="flex items-center gap-3">
            {sedi.data && sedi.data.length > 1 && (
              <label className="flex items-center gap-2 text-sm">
                <span className="text-muted-foreground">Sede:</span>
                <select
                  value={sedeSelezionata ?? ""}
                  onChange={(e) => setSedeSelezionata(e.target.value === "" ? null : Number(e.target.value))}
                  className="rounded-lg border bg-background px-3 py-1.5 text-sm font-medium"
                >
                  {session.user.ruolo === "ceo" && <option value="">Tutte le sedi</option>}
                  {sedi.data.map((s) => (
                    <option key={s.id} value={s.id}>{s.nome}</option>
                  ))}
                </select>
              </label>
            )}
            {session.demo && <span className="rounded-full bg-secondary/10 px-3 py-1 text-xs font-semibold text-secondary">Dati dimostrativi</span>}
            <button onClick={() => { clearSession(); navigate({ to: "/" }); }} className="rounded-lg border px-3 py-2 text-sm md:hidden">Esci</button>
          </div>
        </header>

        {flotta.isError && (flotta.error as { status?: number })?.status !== 401 && (
          <div className="mt-6 rounded-xl border border-destructive/30 bg-destructive/8 p-4 text-sm text-destructive">{(flotta.error as Error).message}</div>
        )}

        <section className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <Kpi icon={Car} label="Veicoli in flotta" value={tot} hint={`${sedi.data?.length ?? Object.keys(SEDI).length} sedi`} />
          <Kpi icon={Wrench} label="Veicoli fermi" value={fermiCount} hint="Manutenzione o danno" />
          <Kpi icon={CalendarClock} label="Prenotazioni attive" value={data?.prenotazioni.filter((p) => ["confermata", "in_corso", "richiesta"].includes(p.stato)).length ?? 0} hint="Richieste, confermate, in corso" />
        </section>

        {(kpiRiepilogo.data?.length ?? 0) > 0 && (
          <section className="mt-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-2xl font-semibold">KPI economici per sede</h2>
              <span className="rounded-full bg-muted px-3 py-1 text-xs font-semibold text-muted-foreground">
                Export team DAI · {kpiRiepilogo.data?.[0]?.mese ?? ""}
              </span>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
              {(kpiRiepilogo.data ?? []).map((k) => (
                <div key={k.sede_id} className={`rounded-2xl border bg-card p-5 shadow-card ${k.sede_id === sedeEffettiva ? "ring-2 ring-primary/40" : ""}`}>
                  <div className="flex items-center justify-between">
                    <h3 className="font-display font-semibold">{k.sede_nome}</h3>
                    <span className="flex items-center gap-1 text-sm font-semibold text-primary"><Star className="h-3.5 w-3.5" /> {k.valutazione_media.toFixed(2)}</span>
                  </div>
                  <div className="mt-3 space-y-2 text-sm">
                    <div className="flex items-center justify-between">
                      <span className="flex items-center gap-1.5 text-muted-foreground"><Euro className="h-3.5 w-3.5" /> Ricavi mese</span>
                      <span className="font-semibold">{k.ricavi_eur.toLocaleString("it-IT", { style: "currency", currency: "EUR", maximumFractionDigits: 0 })}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="flex items-center gap-1.5 text-muted-foreground"><Wrench className="h-3.5 w-3.5" /> Giorni fermo</span>
                      <span className="font-semibold">{k.giorni_fermo.toLocaleString("it-IT")}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-muted-foreground">Noleggi</span>
                      <span className="font-semibold">{k.noleggi_effettivi}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        <section className="mt-6 grid gap-4 xl:grid-cols-3">
          <Card className="xl:col-span-2" title="Domanda prevista per sede" subtitle={session.demo ? "Dati dimostrativi · settimana corrente" : "Noleggi settimanali previsti · modello DAI (ridge_v1)"}>
            <div className="h-64">
              {session.demo ? (
                <ResponsiveContainer>
                  <AreaChart data={demoDomanda} margin={{ left: -20, right: 8 }}>
                    <defs>
                      {["torino", "alba", "bardonecchia", "stresa", "casale"].map((k, i) => (
                        <linearGradient key={k} id={`g-${k}`} x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor={CHART[i % CHART.length]} stopOpacity={0.35} /><stop offset="100%" stopColor={CHART[i % CHART.length]} stopOpacity={0} />
                        </linearGradient>
                      ))}
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                    <XAxis dataKey="giorno" stroke="var(--muted-foreground)" fontSize={12} tickLine={false} axisLine={false} />
                    <YAxis stroke="var(--muted-foreground)" fontSize={12} tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={{ borderRadius: 10, border: "1px solid var(--border)", background: "var(--card)" }} />
                    <Area dataKey="torino" name="Torino Lingotto" stroke={CHART[0]} fill="url(#g-torino)" strokeWidth={2} />
                    <Area dataKey="alba" name="Alba" stroke={CHART[1]} fill="url(#g-alba)" strokeWidth={2} />
                    <Area dataKey="bardonecchia" name="Bardonecchia" stroke={CHART[2]} fill="url(#g-bardonecchia)" strokeWidth={2} />
                    <Area dataKey="stresa" name="Stresa" stroke={CHART[3]} fill="url(#g-stresa)" strokeWidth={2} />
                    <Area dataKey="casale" name="Casale Monferrato" stroke={CHART[4]} fill="url(#g-casale)" strokeWidth={2} />
                  </AreaChart>
                </ResponsiveContainer>
              ) : domandaData.length > 0 ? (
                <ResponsiveContainer>
                  <AreaChart data={domandaData} margin={{ left: -20, right: 8 }}>
                    <defs>
                      {serieSedi.map((s, i) => (
                        <linearGradient key={s.chiave} id={`g-${s.chiave}`} x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor={CHART[i % CHART.length]} stopOpacity={0.35} /><stop offset="100%" stopColor={CHART[i % CHART.length]} stopOpacity={0} />
                        </linearGradient>
                      ))}
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                    <XAxis dataKey="label" stroke="var(--muted-foreground)" fontSize={12} tickLine={false} axisLine={false} />
                    <YAxis stroke="var(--muted-foreground)" fontSize={12} tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={{ borderRadius: 10, border: "1px solid var(--border)", background: "var(--card)" }} />
                    {serieSedi.map((s, i) => (
                      <Area key={s.chiave} dataKey={s.chiave} name={s.nome} stroke={CHART[i % CHART.length]} fill={`url(#g-${s.chiave})`} strokeWidth={2} />
                    ))}
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-64 items-center justify-center text-sm text-muted-foreground">
                  Previsioni non disponibili: importa i dati DAI con <code className="mx-1 rounded bg-muted px-1.5 py-0.5">--analytics</code>
                </div>
              )}
            </div>
          </Card>
          <Card title="Stato veicoli" subtitle="Distribuzione attuale">
            <div className="h-44">
              <ResponsiveContainer>
                <PieChart>
                  <Pie data={pie} dataKey="value" innerRadius={48} outerRadius={72} paddingAngle={3} stroke="none">
                    {pie.map((_, i) => <Cell key={i} fill={CHART[i % CHART.length]} />)}
                  </Pie>
                  <Tooltip contentStyle={{ borderRadius: 10, border: "1px solid var(--border)", background: "var(--card)" }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <ul className="mt-2 space-y-1.5 text-sm">
              {pie.map((p, i) => (
                <li key={p.name} className="flex items-center justify-between">
                  <span className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: CHART[i % CHART.length] }} />{p.name}</span>
                  <span className="font-semibold">{p.value}</span>
                </li>
              ))}
            </ul>
          </Card>
        </section>

        <section className="mt-6 grid gap-4 xl:grid-cols-3">
          <Card title="Fermi prioritari" subtitle="Veicoli da rimettere in servizio" icon={AlertTriangle}>
            <ul className="space-y-3">
              {(fermi.data ?? []).map((f) => (
                <li key={f.veicolo.id} className="rounded-lg border p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-display font-semibold">{f.veicolo.targa}</span>
                    <span className="rounded-full bg-destructive/10 px-2 py-0.5 text-xs font-semibold text-destructive">{f.giorni_fermo} gg</span>
                  </div>
                  {nomeVeicolo(f.veicolo) && (
                    <p className="mt-0.5 text-xs font-medium">{nomeVeicolo(f.veicolo)}</p>
                  )}
                  <p className="mt-1 text-sm text-muted-foreground">{f.motivo}</p>
                  <p className="mt-1 text-xs text-muted-foreground">{f.veicolo.tipologia ?? TIPO[f.veicolo.tipo] ?? f.veicolo.tipo} · {sede(f.veicolo.sede_id)}</p>
                </li>
              ))}
              {fermi.data?.length === 0 && <p className="text-sm text-muted-foreground">Nessun veicolo fermo.</p>}
            </ul>
          </Card>
          <Card className="xl:col-span-2" title="Prenotazioni" subtitle="Ultime e prossime">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr><th className="pb-3">#</th><th className="pb-3">Veicolo</th><th className="pb-3">Ritiro</th><th className="pb-3">Riconsegna</th><th className="pb-3">Stato</th></tr>
                </thead>
                <tbody>
                  {(data?.prenotazioni ?? []).slice(0, 8).map((p) => (
                    <tr key={p.id} className="border-t">
                      <td className="py-3 text-muted-foreground">{p.id}</td>
                      <td className="py-3 font-semibold">{targa(p.veicolo_id)}</td>
                      <td className="py-3">{fmt(p.inizio)}</td>
                      <td className="py-3">{fmt(p.fine)}</td>
                      <td className="py-3"><span className="rounded-full bg-accent px-2.5 py-1 text-xs font-semibold text-accent-foreground">{STATO_PREN[p.stato] ?? p.stato}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </section>

        <section id="flotta" className="mt-6">
          <Card title="Flotta" subtitle="Aggiorna lo stato dei veicoli"
            action={
              <label className="flex h-9 items-center gap-2 rounded-lg border bg-background px-3 text-sm">
                <Search className="h-4 w-4 text-muted-foreground" />
                <input value={filtro} onChange={(e) => setFiltro(e.target.value)} placeholder="Cerca targa, modello, tipo, sede" className="w-56 bg-transparent outline-none" />
              </label>
            }>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr><th className="pb-3">Veicolo</th><th className="pb-3">Tipo</th><th className="pb-3">Sede</th><th className="pb-3 text-right">Km</th><th className="pb-3 pl-6">Stato</th><th className="pb-3">Modifica</th></tr>
                </thead>
                <tbody>
                  {veicoli.map((v) => {
                    const s = STATO_VEICOLO[v.stato];
                    const nome = nomeVeicolo(v);
                    const specs = specificheVeicolo(v);
                    return (
                      <tr key={v.id} className="border-t">
                        <td className="py-3">
                          <div className="font-display font-semibold">{v.targa}</div>
                          {nome && <div className="text-xs text-muted-foreground">{nome}</div>}
                        </td>
                        <td className="py-3">
                          <div>{v.tipologia ?? TIPO[v.tipo] ?? v.tipo}</div>
                          {specs && <div className="text-xs text-muted-foreground">{specs}</div>}
                        </td>
                        <td className="py-3 text-muted-foreground">{sede(v.sede_id)}</td>
                        <td className="py-3 text-right tabular-nums">{v.km.toLocaleString("it-IT")}</td>
                        <td className="py-3 pl-6"><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${s?.tone ?? "bg-muted"}`}>{s?.label ?? v.stato}</span></td>
                        <td className="py-3">
                          <select aria-label={`Stato ${v.targa}`} value={v.stato} disabled={cambiaStato.isPending}
                            onChange={(e) => cambiaStato.mutate({ id: v.id, stato: e.target.value })}
                            className="rounded-md border bg-background px-2 py-1 text-sm">
                            {Object.entries(STATO_VEICOLO).map(([k, o]) => <option key={k} value={k}>{o.label}</option>)}
                          </select>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {flotta.isLoading && <p className="py-6 text-center text-sm text-muted-foreground">Caricamento…</p>}
            </div>
          </Card>
        </section>

        {isStaffMfa && (
          <section id="sicurezza" className="mt-6">
            <Card title="Sicurezza account" subtitle="Autenticazione a due fattori (TOTP) per il personale" icon={ShieldCheck}>
              {security.data?.mfa_attiva ? (
                <div className="space-y-4">
                  <p className="text-sm">
                    MFA <strong>attivo</strong>: al login è richiesto il codice della tua app authenticator.
                  </p>
                  {mfaRecovery && (
                    <div className="rounded-lg border border-warning/30 bg-warning/8 p-3 text-sm">
                      <p className="font-semibold">Recovery code monouso: salvali ora, non saranno mostrati di nuovo.</p>
                      <pre className="mt-2 overflow-x-auto text-xs">{mfaRecovery.join("\n")}</pre>
                      <button type="button" onClick={() => setMfaRecovery(null)} className="mt-2 text-xs underline">
                        Ho salvato i codici
                      </button>
                    </div>
                  )}
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="password" value={mfaPassword} onChange={(e) => setMfaPassword(e.target.value)}
                      aria-label="Password corrente per disattivare il MFA" placeholder="Password corrente"
                      className="rounded-lg border bg-background px-3 py-2 text-sm"
                    />
                    <button
                      type="button" onClick={() => disableMut.mutate(mfaPassword)}
                      disabled={disableMut.isPending || !mfaPassword}
                      className="rounded-lg border px-3 py-2 text-sm font-semibold text-destructive transition hover:bg-destructive/10 disabled:opacity-50"
                    >
                      Disattiva MFA
                    </button>
                  </div>
                </div>
              ) : (
                <div className="space-y-4">
                  <p className="text-sm">
                    MFA non attivo. Attivalo con un'app authenticator: al login verrà richiesto il codice a 6 cifre.
                  </p>
                  {mfaError && <p className="rounded-lg border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive">{mfaError}</p>}
                  {mfaSetupData ? (
                    <div className="space-y-3">
                      <p className="text-xs text-muted-foreground">1. Aggiungi l'account alla tua app authenticator (URI otpauth):</p>
                      <pre className="overflow-x-auto rounded-lg bg-muted p-3 text-xs">{mfaSetupData.otpauth_uri}</pre>
                      <p className="text-xs text-muted-foreground">2. Conferma con un codice a 6 cifre generato dall'app:</p>
                      <div className="flex flex-wrap gap-2">
                        <input
                          type="text" inputMode="numeric" maxLength={6} value={mfaCode}
                          onChange={(e) => setMfaCode(e.target.value)} aria-label="Codice MFA di conferma" placeholder="123456"
                          className="rounded-lg border bg-background px-3 py-2 text-sm"
                        />
                        <button
                          type="button" onClick={() => enableMut.mutate(mfaCode)}
                          disabled={enableMut.isPending || mfaCode.length !== 6}
                          className="rounded-lg bg-gradient-brand px-3 py-2 text-sm font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-50"
                        >
                          Conferma e attiva
                        </button>
                      </div>
                    </div>
                  ) : (
                    <button
                      type="button" onClick={() => setupMut.mutate()} disabled={setupMut.isPending}
                      className="rounded-lg bg-gradient-brand px-3 py-2 text-sm font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-50"
                    >
                      Attiva MFA
                    </button>
                  )}
                </div>
              )}
            </Card>
          </section>
        )}

        {puoOperativita && (
          <section id="operativita" className="mt-6">
            <Card title="Operatività sede" subtitle="Check-in e check-out con ispezione e foto" icon={ClipboardCheck}>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                    <tr><th className="pb-3">Veicolo</th><th className="pb-3">Periodo</th><th className="pb-3">Stato</th><th className="pb-3 text-right">Azione</th></tr>
                  </thead>
                  <tbody>
                    {prenotazioniOperative.map((p) => {
                      const v = data?.veicoli.find((x) => x.id === p.veicolo_id);
                      const inArrivo = p.stato === "richiesta" || p.stato === "confermata";
                      return (
                        <tr key={p.id} className="border-t">
                          <td className="py-3 font-semibold">{v?.targa ?? `#${p.veicolo_id}`}</td>
                          <td className="py-3 text-muted-foreground">{fmt(p.inizio)} → {fmt(p.fine)}</td>
                          <td className="py-3"><span className="rounded-full bg-accent px-2.5 py-1 text-xs font-semibold text-accent-foreground">{STATO_PREN[p.stato] ?? p.stato}</span></td>
                          <td className="py-3 text-right">
                            <button type="button" onClick={() => apriAzione(p, inArrivo ? "ritiro" : "riconsegna")}
                              className="rounded-lg bg-gradient-brand px-3 py-1.5 text-xs font-semibold text-primary-foreground shadow-glow transition hover:brightness-110">
                              {inArrivo ? "Check-in" : "Check-out"}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                {prenotazioniOperative.length === 0 && (
                  <p className="py-4 text-center text-sm text-muted-foreground">Nessuna prenotazione in attesa di check-in o check-out per questa sede.</p>
                )}
              </div>
            </Card>
          </section>
        )}

        {azione && (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
            role="dialog"
            aria-modal="true"
            aria-label={azione.fase === "ritiro" ? "Check-in prenotazione" : "Check-out prenotazione"}
          >
            <form
              onSubmit={(e) => { e.preventDefault(); ispezioneMut.mutate(); }}
              className="w-full max-w-md space-y-4 rounded-2xl border bg-card p-5 shadow-card"
            >
              <div>
                <h3 className="font-semibold">{azione.fase === "ritiro" ? "Check-in (ritiro)" : "Check-out (riconsegna)"}</h3>
                <p className="text-xs text-muted-foreground">
                  {veicoloAzione?.targa ?? `#${azione.p.veicolo_id}`} · {fmt(azione.p.inizio)} → {fmt(azione.p.fine)}
                </p>
              </div>
              <label className="block text-sm">
                <span className="mb-1 block text-xs font-medium text-muted-foreground">Chilometri</span>
                <input
                  type="number" min={0} required value={formIspezione.km}
                  onChange={(e) => setFormIspezione((prev) => ({ ...prev, km: e.target.value }))}
                  aria-label="Chilometri" className="w-full rounded-lg border bg-background px-3 py-2 text-sm"
                />
              </label>
              <label className="block text-sm">
                <span className="mb-1 block text-xs font-medium text-muted-foreground">
                  {isEbikeAzione ? "Batteria (%)" : "Carburante (%)"}
                </span>
                <input
                  type="number" min={0} max={100} value={formIspezione.livello}
                  onChange={(e) => setFormIspezione((prev) => ({ ...prev, livello: e.target.value }))}
                  aria-label={isEbikeAzione ? "Batteria" : "Carburante"} className="w-full rounded-lg border bg-background px-3 py-2 text-sm"
                />
              </label>
              <div className="text-sm">
                <span className="mb-1 block text-xs font-medium text-muted-foreground">Foto ispezione (facoltativa)</span>
                <input
                  type="file" accept="image/*" onChange={handleFotoIspezione}
                  aria-label="Foto ispezione" className="w-full rounded-lg border bg-background px-3 py-2 text-sm"
                />
                {formIspezione.fotoNome && (
                  <p className="mt-1 text-xs text-muted-foreground">Allegata: {formIspezione.fotoNome}</p>
                )}
              </div>
              <label className="block text-sm">
                <span className="mb-1 block text-xs font-medium text-muted-foreground">Note</span>
                <textarea
                  rows={2} value={formIspezione.note}
                  onChange={(e) => setFormIspezione((prev) => ({ ...prev, note: e.target.value }))}
                  aria-label="Note ispezione" className="w-full rounded-lg border bg-background px-3 py-2 text-sm"
                />
              </label>
              {azione.fase === "riconsegna" && (
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox" checked={formIspezione.danni}
                    onChange={(e) => setFormIspezione((prev) => ({ ...prev, danni: e.target.checked }))}
                    aria-label="Danni rilevati"
                  />
                  Danni rilevati alla riconsegna
                </label>
              )}
              {erroreIspezione && (
                <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive">{erroreIspezione}</p>
              )}
              <div className="flex gap-2">
                <button type="button" onClick={() => setAzione(null)}
                  className="flex-1 rounded-lg border px-3 py-2 text-sm font-semibold transition hover:bg-accent">
                  Annulla
                </button>
                <button type="submit" disabled={ispezioneMut.isPending}
                  className="flex-1 rounded-lg bg-gradient-brand px-3 py-2 text-sm font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-50">
                  {ispezioneMut.isPending ? "Invio…" : azione.fase === "ritiro" ? "Conferma check-in" : "Conferma check-out"}
                </button>
              </div>
            </form>
          </div>
        )}

        {session.user.ruolo === "admin" && (
          <section id="utenti" className="mt-6">
            <Card title="Gestione utenti" subtitle="Crea operatori, cambia ruolo e assegna la sede" icon={Users}>
              <form
                className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-5"
                onSubmit={(e) => { e.preventDefault(); creaUtenteMut.mutate(); }}
              >
                <input
                  type="email" required placeholder="email@buby.it" value={nuovoUtente.email}
                  onChange={(e) => setNuovoUtente((p) => ({ ...p, email: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm" aria-label="Email nuovo utente"
                />
                <input
                  type="password" required minLength={8} placeholder="Password (min 8)" value={nuovoUtente.password}
                  onChange={(e) => setNuovoUtente((p) => ({ ...p, password: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm" aria-label="Password nuovo utente"
                />
                <select
                  value={nuovoUtente.ruolo} onChange={(e) => setNuovoUtente((p) => ({ ...p, ruolo: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm" aria-label="Ruolo nuovo utente"
                >
                  <option value="operatore">Operatore</option>
                  <option value="cliente">Cliente</option>
                  <option value="ceo">CEO</option>
                  <option value="admin">Admin</option>
                </select>
                <select
                  value={nuovoUtente.sede_id} onChange={(e) => setNuovoUtente((p) => ({ ...p, sede_id: e.target.value }))}
                  disabled={nuovoUtente.ruolo !== "operatore"}
                  className="rounded-lg border bg-background px-3 py-2 text-sm disabled:opacity-50" aria-label="Sede nuovo operatore"
                >
                  <option value="">Sede (operatori)</option>
                  {(sedi.data ?? []).map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
                </select>
                <button
                  type="submit" disabled={creaUtenteMut.isPending}
                  className="flex items-center justify-center gap-2 rounded-lg bg-gradient-brand px-3 py-2 text-sm font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60"
                >
                  <UserPlus className="h-4 w-4" /> Crea utente
                </button>
              </form>
              {erroreUtente && (
                <p className="mb-4 rounded-lg border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive">{erroreUtente}</p>
              )}
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                    <tr><th className="pb-3">Email</th><th className="pb-3">Ruolo</th><th className="pb-3">Sede</th><th className="pb-3 text-right">Azioni</th></tr>
                  </thead>
                  <tbody>
                    {(utenti.data ?? []).map((u) => (
                      <tr key={u.id} className="border-t">
                        <td className="py-3 font-semibold">{u.email}{u.email === session.user.email && <span className="ml-2 rounded-full bg-muted px-2 py-0.5 text-xs">tu</span>}</td>
                        <td className="py-3">
                          <select
                            aria-label={`Ruolo ${u.email}`} value={u.ruolo} disabled={cambiaRuoloMut.isPending || u.email === session.user.email}
                            onChange={(e) => cambiaRuoloMut.mutate({ row: u, ruolo: e.target.value, sedeId: e.target.value === "operatore" ? u.sede_id : null })}
                            className="rounded-md border bg-background px-2 py-1 text-sm"
                          >
                            <option value="cliente">Cliente</option>
                            <option value="operatore">Operatore</option>
                            <option value="ceo">CEO</option>
                            <option value="admin">Admin</option>
                          </select>
                        </td>
                        <td className="py-3 text-muted-foreground">
                          {u.ruolo === "operatore"
                            ? (
                              <select
                                aria-label={`Sede ${u.email}`} value={u.sede_id ?? ""} disabled={cambiaRuoloMut.isPending}
                                onChange={(e) => cambiaRuoloMut.mutate({ row: u, ruolo: u.ruolo, sedeId: e.target.value ? Number(e.target.value) : null })}
                                className="rounded-md border bg-background px-2 py-1 text-sm"
                              >
                                <option value="">—</option>
                                {(sedi.data ?? []).map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
                              </select>
                            )
                            : sede(u.sede_id)}
                        </td>
                        <td className="py-3 text-right">
                          <button
                            type="button" disabled={eliminaMut.isPending || u.email === session.user.email}
                            onClick={() => { if (window.confirm(`Eliminare l'utente ${u.email}?`)) eliminaMut.mutate(u); }}
                            className="rounded-md border p-2 text-destructive transition hover:bg-destructive/10 disabled:opacity-40"
                            aria-label={`Elimina ${u.email}`}
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {utenti.isLoading && <p className="py-6 text-center text-sm text-muted-foreground">Caricamento…</p>}
              </div>
            </Card>
          </section>
        )}
      </main>
    </div>
  );
}

function Kpi({ icon: Icon, label, value, hint, accent }: { icon: typeof Car; label: string; value: string | number; hint: string; accent?: boolean }) {
  return (
    <div className={`rounded-2xl p-5 shadow-card ${accent ? "bg-gradient-brand text-primary-foreground" : "border bg-card"}`}>
      <div className="flex items-center justify-between">
        <span className={`text-sm ${accent ? "opacity-85" : "text-muted-foreground"}`}>{label}</span>
        <span className={`flex h-9 w-9 items-center justify-center rounded-lg ${accent ? "bg-primary-foreground/15" : "bg-accent text-accent-foreground"}`}><Icon className="h-4 w-4" /></span>
      </div>
      <div className="mt-3 font-display text-3xl font-semibold">{value}</div>
      <div className={`mt-1 text-xs ${accent ? "opacity-75" : "text-muted-foreground"}`}>{hint}</div>
    </div>
  );
}

function Card({ title, subtitle, children, className = "", action, icon: Icon }: { title: string; subtitle?: string; children: React.ReactNode; className?: string; action?: React.ReactNode; icon?: typeof Car }) {
  return (
    <div className={`rounded-2xl border bg-card p-5 shadow-card ${className}`}>
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h3 className="flex items-center gap-2 font-semibold">{Icon && <Icon className="h-4 w-4 text-primary" />}{title}</h3>
          {subtitle && <p className="text-xs text-muted-foreground">{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </div>
  );
}
