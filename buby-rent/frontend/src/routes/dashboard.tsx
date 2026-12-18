import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertCircle, AlertTriangle, CalendarClock, Car, CheckCircle2, ClipboardCheck, Euro, Gauge, LayoutDashboard, LogOut, MessageSquare, Plus, Search, ShieldCheck, Star, Trash2, Truck, UserPlus, Users, Wrench } from "lucide-react";
import { aggiornaStatoTrasferimento, aggiornaUtente, assegnaComunicazioneInterna, checkinPrenotazione, checkoutPrenotazione, createComunicazioneInterna, createManutenzione, createTrasferimento, createUtente, eliminaUtente, getDashboardComunicazioni, getDashboardFlotta, getDashboardManutenzioni, getDashboardPrenotazioni, getDashboardSegnalazioni, getDashboardTrasferimenti, getFermi, getMe, getOperatori, getSedi, getKpiDaiRiepilogo, getKpiDaiSede, getPrevisioniDomanda, getUtenti, mfaDisable, mfaEnable, mfaSetup, rientroServizioVeicolo, setStatoVeicolo, uploadFoto, validaClassificazione, type ComunicazioneInterna, type DashboardFlotta, type FermoVeicolo, type IspezioneIn, type KpiRiepilogoSede, type Manutenzione, type MfaSetup, type Operatore, type PrenotazioneOut, type PrevisioneDomanda, type Sede, type SegnalazioneDashboard, type Trasferimento, type UtenteAdminOut } from "@/lib/api";
import { clearSession, readSession, type Session } from "@/lib/session";
import { demoComunicazioni, demoDomanda, demoFermi, demoFlotta, demoKpiRiepilogo, demoManutenzioni, demoSegnalazioni, demoTrasferimenti, SEDI } from "@/lib/demo";
import { nomeVeicolo, RUOLO, SEDE_LABELS, specificheVeicolo, STATO_MANUTENZIONE, STATO_PREN, STATO_TRASFERIMENTO, STATO_VEICOLO, TIPO } from "@/lib/labels";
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
const fmt = (d: string | null | undefined) =>
  d ? new Date(d).toLocaleString("it-IT", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "—";

function Dashboard() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [session, setSession] = useState<Session | null>(null);
  const [sezioneAttiva, setSezioneAttiva] = useState("panoramica");
  const [filtro, setFiltro] = useState("");
  const [sedeSelezionata, setSedeSelezionata] = useState<number | null>(null);
  const [filtroStatoPren, setFiltroStatoPren] = useState<string>("attive");
  const [filtroPren, setFiltroPren] = useState("");
  const [filtroStatoManut, setFiltroStatoManut] = useState<string>("");
  const [filtroStatoTrasf, setFiltroStatoTrasf] = useState<string>("");
  const [ricercaSeg, setRicercaSeg] = useState<string>("");
  const [filtroCatSeg, setFiltroCatSeg] = useState<string>("");
  const [soloPendingSeg, setSoloPendingSeg] = useState<boolean>(false);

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
  const tutteLeSedi = useMemo<Sede[]>(() => {
    if (sedi.data && sedi.data.length > 1) return sedi.data;
    return Object.entries(SEDE_LABELS).map(([id, nome]) => ({ id: Number(id), nome, citta: nome }));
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
  const prenotazioniExtra = useQuery<PrenotazioneOut[]>({
    queryKey: ["prenotazioni-dashboard", session?.token, sedeEffettiva, filtroStatoPren],
    enabled: !!session && !adminAttendeSede && filtroStatoPren !== "attive",
    queryFn: () => {
      if (session!.demo) {
        return Promise.resolve(
          filtroStatoPren === "tutte"
            ? demoFlotta.prenotazioni
            : demoFlotta.prenotazioni.filter((p) => p.stato === filtroStatoPren),
        );
      }
      return getDashboardPrenotazioni(
        session!.token,
        sedeEffettiva,
        filtroStatoPren === "tutte" ? null : filtroStatoPren,
        50,
      );
    },
  });
  const manutenzioni = useQuery<Manutenzione[]>({
    queryKey: ["manutenzioni-dashboard", session?.token, sedeEffettiva, filtroStatoManut],
    enabled: !!session && !adminAttendeSede,
    queryFn: () => {
      if (session!.demo) {
        return Promise.resolve(
          filtroStatoManut ? demoManutenzioni.filter((m) => m.stato === filtroStatoManut) : demoManutenzioni,
        );
      }
      return getDashboardManutenzioni(session!.token, sedeEffettiva, filtroStatoManut || null);
    },
  });
  const trasferimenti = useQuery<Trasferimento[]>({
    queryKey: ["trasferimenti-dashboard", session?.token, sedeEffettiva, filtroStatoTrasf],
    enabled: !!session && !adminAttendeSede,
    queryFn: () => {
      if (session!.demo) {
        return Promise.resolve(
          filtroStatoTrasf ? demoTrasferimenti.filter((t) => t.stato === filtroStatoTrasf) : demoTrasferimenti,
        );
      }
      return getDashboardTrasferimenti(session!.token, sedeEffettiva, filtroStatoTrasf || null);
    },
  });
  const segnalazioni = useQuery<SegnalazioneDashboard[]>({
    queryKey: ["segnalazioni-dashboard", session?.token, sedeEffettiva, ricercaSeg, filtroCatSeg, soloPendingSeg],
    enabled: !!session && !adminAttendeSede,
    queryFn: () => {
      if (session!.demo) {
        return Promise.resolve(
          demoSegnalazioni.filter((s) => {
            if (filtroCatSeg && s.categoria !== filtroCatSeg) return false;
            if (soloPendingSeg && (!s.classificazione || s.classificazione.validato_il != null)) return false;
            if (ricercaSeg.trim() && !`${s.oggetto ?? ""} ${s.testo}`.toLowerCase().includes(ricercaSeg.trim().toLowerCase())) return false;
            return true;
          }),
        );
      }
      return getDashboardSegnalazioni(session!.token, sedeEffettiva, {
        q: ricercaSeg,
        categoria: filtroCatSeg || undefined,
        soloPending: soloPendingSeg,
        limit: 50,
      });
    },
  });
  const comunicazioni = useQuery<ComunicazioneInterna[]>({
    queryKey: ["comunicazioni-dashboard", session?.token],
    enabled: !!session,
    queryFn: () =>
      session!.demo ? Promise.resolve([...demoComunicazioni]) : getDashboardComunicazioni(session!.token),
  });
  const operatori = useQuery<Operatore[]>({
    queryKey: ["operatori-dashboard", session?.token],
    enabled: !!session && !session.demo && (session.user.ruolo === "admin" || session.user.ruolo === "ceo"),
    queryFn: () => getOperatori(session!.token),
  });

  // Analytics DAI: KPI mensili per sede (admin/CEO: tutte le sedi; operatore: propria sede) + previsioni di domanda
  const puoVedereKpiTutte = !!session && (session.user.ruolo === "admin" || session.user.ruolo === "ceo");
  const sedeOperatoreKpi = session?.user.ruolo === "operatore" ? session.user.sede_id : null;
  const kpiRiepilogo = useQuery<KpiRiepilogoSede[]>({
    queryKey: ["kpi-dai-riepilogo", session?.token, session?.user.ruolo, sedeOperatoreKpi],
    enabled: puoVedereKpiTutte || sedeOperatoreKpi != null,
    queryFn: async () => {
      if (session!.demo) {
        return sedeOperatoreKpi != null
          ? demoKpiRiepilogo.filter((k) => k.sede_id === sedeOperatoreKpi)
          : demoKpiRiepilogo;
      }
      if (sedeOperatoreKpi != null) {
        return (await getKpiDaiSede(session!.token, sedeOperatoreKpi, 1)).slice(0, 1);
      }
      return getKpiDaiRiepilogo(session!.token);
    },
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
      qc.invalidateQueries({ queryKey: ["prenotazioni-dashboard"] });
    },
    onError: (e: Error) => setErroreIspezione(e.message),
  });

  // --- Manutenzioni operative ---
  const [nuovaManut, setNuovaManut] = useState({
    veicolo_id: "",
    descrizione: "",
    stato: "programmata",
    inizio: "",
  });
  const [erroreManut, setErroreManut] = useState<string | null>(null);
  const creaManutMut = useMutation({
    mutationFn: () => {
      const veicoloId = Number(nuovaManut.veicolo_id);
      if (!veicoloId) throw new Error("Seleziona un veicolo");
      if (session!.demo) {
        const v = demoFlotta.veicoli.find((x) => x.id === veicoloId) ?? null;
        const m: Manutenzione = {
          id: Date.now(),
          veicolo_id: veicoloId,
          veicolo: v,
          descrizione: nuovaManut.descrizione.trim(),
          stato: nuovaManut.stato,
          inizio: nuovaManut.inizio || new Date().toISOString(),
          fine: null,
        };
        demoManutenzioni.unshift(m);
        if (v && (nuovaManut.stato === "programmata" || nuovaManut.stato === "in_corso")) v.stato = "in_manutenzione";
        return Promise.resolve(m);
      }
      return createManutenzione(session!.token, veicoloId, {
        descrizione: nuovaManut.descrizione.trim(),
        stato: nuovaManut.stato,
        inizio: nuovaManut.inizio || null,
      });
    },
    onSuccess: () => {
      setNuovaManut({ veicolo_id: "", descrizione: "", stato: "programmata", inizio: "" });
      setErroreManut(null);
      qc.invalidateQueries({ queryKey: ["manutenzioni-dashboard"] });
      qc.invalidateQueries({ queryKey: ["flotta"] });
      qc.invalidateQueries({ queryKey: ["fermi"] });
    },
    onError: (e: Error) => setErroreManut(e.message),
  });
  const rientroServizioMut = useMutation({
    mutationFn: (veicoloId: number) => {
      if (session!.demo) {
        const v = demoFlotta.veicoli.find((x) => x.id === veicoloId);
        if (v) v.stato = "disponibile";
        demoManutenzioni.forEach((m) => {
          if (m.veicolo_id === veicoloId && (m.stato === "programmata" || m.stato === "in_corso")) {
            m.stato = "completata";
            m.fine = new Date().toISOString();
          }
        });
        return Promise.resolve(v!);
      }
      return rientroServizioVeicolo(session!.token, veicoloId);
    },
    onSuccess: () => {
      setErroreManut(null);
      qc.invalidateQueries({ queryKey: ["manutenzioni-dashboard"] });
      qc.invalidateQueries({ queryKey: ["flotta"] });
      qc.invalidateQueries({ queryKey: ["fermi"] });
    },
    onError: (e: Error) => setErroreManut(e.message),
  });

  // --- Trasferimenti operativi ---
  const [nuovoTrasf, setNuovoTrasf] = useState({
    veicolo_id: "",
    sede_destinazione_id: "",
    stato: "programmato",
    note: "",
  });
  const [erroreTrasf, setErroreTrasf] = useState<string | null>(null);
  const veicoloTrasfSelezionato = flotta.data?.veicoli.find((v) => v.id === Number(nuovoTrasf.veicolo_id));
  const creaTrasfMut = useMutation({
    mutationFn: () => {
      const veicoloId = Number(nuovoTrasf.veicolo_id);
      const destId = Number(nuovoTrasf.sede_destinazione_id);
      if (!veicoloId) throw new Error("Seleziona un veicolo");
      if (!destId) throw new Error("Seleziona la sede di destinazione");
      if (session!.demo) {
        const v = demoFlotta.veicoli.find((x) => x.id === veicoloId) ?? null;
        const t: Trasferimento = {
          id: Date.now(),
          veicolo_id: veicoloId,
          veicolo: v,
          sede_origine_id: v?.sede_id ?? 1,
          sede_destinazione_id: destId,
          inizio: new Date().toISOString(),
          fine: null,
          stato: nuovoTrasf.stato,
          note: nuovoTrasf.note.trim() || null,
        };
        demoTrasferimenti.unshift(t);
        if (v) v.stato = "in_trasferimento";
        return Promise.resolve(t);
      }
      return createTrasferimento(session!.token, veicoloId, {
        sede_destinazione_id: destId,
        stato: nuovoTrasf.stato,
        note: nuovoTrasf.note.trim() || null,
      });
    },
    onSuccess: () => {
      setNuovoTrasf({ veicolo_id: "", sede_destinazione_id: "", stato: "programmato", note: "" });
      setErroreTrasf(null);
      qc.invalidateQueries({ queryKey: ["trasferimenti-dashboard"] });
      qc.invalidateQueries({ queryKey: ["flotta"] });
      qc.invalidateQueries({ queryKey: ["fermi"] });
    },
    onError: (e: Error) => setErroreTrasf(e.message),
  });
  const statoTrasfMut = useMutation({
    mutationFn: ({ id, stato }: { id: number; stato: string }) => {
      if (session!.demo) {
        const t = demoTrasferimenti.find((x) => x.id === id);
        if (t) {
          t.stato = stato;
          const v = demoFlotta.veicoli.find((x) => x.id === t.veicolo_id);
          if (v && stato === "completato") { v.sede_id = t.sede_destinazione_id; v.stato = "disponibile"; }
          else if (v && stato === "annullato") { v.stato = "disponibile"; }
        }
        return Promise.resolve(t!);
      }
      return aggiornaStatoTrasferimento(session!.token, id, stato);
    },
    onSuccess: () => {
      setErroreTrasf(null);
      qc.invalidateQueries({ queryKey: ["trasferimenti-dashboard"] });
      qc.invalidateQueries({ queryKey: ["flotta"] });
      qc.invalidateQueries({ queryKey: ["fermi"] });
    },
    onError: (e: Error) => setErroreTrasf(e.message),
  });

  // Azzera i veicoli selezionati nei form quando cambia la sede attiva
  useEffect(() => {
    setNuovaManut((prev) => ({ ...prev, veicolo_id: "" }));
    setNuovoTrasf((prev) => ({ ...prev, veicolo_id: "", sede_destinazione_id: "" }));
    setNuovaCom((prev) => ({ ...prev, veicolo_id: "", assegnato_a_id: "" }));
    setErroreManut(null);
    setErroreTrasf(null);
    setErroreCom(null);
  }, [sedeEffettiva]);

  // --- Segnalazioni & validazione classificazioni ML ---
  const [bozzeVal, setBozzeVal] = useState<Record<number, { categoria: string; urgenza: string }>>({});
  const [erroreSeg, setErroreSeg] = useState<string | null>(null);
  const validaClassifMut = useMutation({
    mutationFn: ({ segId, categoria, urgenza }: { segId: number; categoria: string; urgenza: string }) => {
      if (session!.demo) {
        const s = demoSegnalazioni.find((x) => x.id === segId);
        if (s && s.classificazione) {
          s.categoria = categoria;
          s.classificazione.categoria_reale = categoria;
          s.classificazione.urgenza_prevista = urgenza;
          s.classificazione.validato_da = session!.user.id;
          s.classificazione.validato_il = new Date().toISOString();
          return Promise.resolve(s.classificazione);
        }
        return Promise.reject(new Error("Classificazione non trovata"));
      }
      return validaClassificazione(session!.token, segId, {
        categoria_reale: categoria,
        urgenza_reale: urgenza,
      });
    },
    onSuccess: () => {
      setErroreSeg(null);
      qc.invalidateQueries({ queryKey: ["segnalazioni-dashboard"] });
    },
    onError: (e: Error) => setErroreSeg(e.message),
  });

  // --- Comunicazioni interne ---
  const [nuovaCom, setNuovaCom] = useState({ testo: "", veicolo_id: "", assegnato_a_id: "" });
  const [erroreCom, setErroreCom] = useState<string | null>(null);
  const creaComMut = useMutation({
    mutationFn: () => {
      const testo = nuovaCom.testo.trim();
      if (!testo) throw new Error("Inserisci il testo della comunicazione");
      const veicoloId = nuovaCom.veicolo_id ? Number(nuovaCom.veicolo_id) : null;
      const assegnatoId = nuovaCom.assegnato_a_id ? Number(nuovaCom.assegnato_a_id) : null;
      if (session!.demo) {
        const c: ComunicazioneInterna = {
          id: Date.now(),
          sede_id: sedeEffettiva,
          veicolo_id: veicoloId,
          testo,
          stato: assegnatoId ? "presa_in_carico" : "aperta",
          creato_da_id: session!.user.id,
          assegnato_a_id: assegnatoId,
          creato_il: new Date().toISOString(),
        };
        demoComunicazioni.unshift(c);
        return Promise.resolve(c);
      }
      return createComunicazioneInterna(session!.token, {
        testo,
        sede_id: session!.user.ruolo === "admin" ? sedeEffettiva : null,
        veicolo_id: veicoloId,
        assegnato_a_id: assegnatoId,
      });
    },
    onSuccess: () => {
      setNuovaCom({ testo: "", veicolo_id: "", assegnato_a_id: "" });
      setErroreCom(null);
      qc.invalidateQueries({ queryKey: ["comunicazioni-dashboard"] });
    },
    onError: (e: Error) => setErroreCom(e.message),
  });
  const assegnaComMut = useMutation({
    mutationFn: ({ id, assegnatoAId }: { id: number; assegnatoAId: number | null }) => {
      if (session!.demo) {
        const c = demoComunicazioni.find((x) => x.id === id);
        if (c) {
          c.assegnato_a_id = assegnatoAId;
          c.stato = assegnatoAId != null ? "presa_in_carico" : "aperta";
        }
        return Promise.resolve(c!);
      }
      return assegnaComunicazioneInterna(session!.token, id, assegnatoAId);
    },
    onSuccess: () => {
      setErroreCom(null);
      qc.invalidateQueries({ queryKey: ["comunicazioni-dashboard"] });
    },
    onError: (e: Error) => setErroreCom(e.message),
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
  const targa = (id: number, v?: { targa?: string | null } | null) =>
    v?.targa ?? data?.veicoli.find((x) => x.id === id)?.targa ?? `#${id}`;

  const prenotazioniBase: PrenotazioneOut[] =
    filtroStatoPren === "attive" ? (data?.prenotazioni ?? []) : (prenotazioniExtra.data ?? []);
  const prenotazioniVisibili = prenotazioniBase.filter((p) => {
    if (!filtroPren.trim()) return true;
    const q = filtroPren.trim().toLowerCase();
    const v = p.veicolo ?? data?.veicoli.find((x) => x.id === p.veicolo_id);
    return `${p.id} ${targa(p.veicolo_id, v)} ${nomeVeicolo(v)} ${STATO_PREN[p.stato] ?? p.stato}`.toLowerCase().includes(q);
  });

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

  const vociNav = useMemo(
    () => [
      { icon: LayoutDashboard, label: "Panoramica", href: "#panoramica", id: "panoramica" },
      { icon: Car, label: "Flotta", href: "#flotta", id: "flotta" },
      { icon: CalendarClock, label: "Prenotazioni", href: "#prenotazioni", id: "prenotazioni" },
      { icon: Wrench, label: "Manutenzioni", href: "#manutenzioni", id: "manutenzioni" },
      { icon: Truck, label: "Trasferimenti", href: "#trasferimenti", id: "trasferimenti" },
      { icon: AlertCircle, label: "Segnalazioni", href: "#segnalazioni", id: "segnalazioni" },
      { icon: MessageSquare, label: "Comunicazioni", href: "#comunicazioni", id: "comunicazioni" },
      ...(session?.user.ruolo === "admin"
        ? [{ icon: Users, label: "Utenti", href: "#utenti", id: "utenti" }]
        : []),
    ],
    [session?.user.ruolo],
  );
  const navRefs = useRef<Record<string, HTMLAnchorElement | null>>({});
  const [indicatore, setIndicatore] = useState<{ top: number; height: number } | null>(null);
  const scrollLockUntil = useRef(0);

  const aggiornaIndicatore = useCallback(() => {
    const el = navRefs.current[sezioneAttiva];
    if (!el || el.offsetHeight <= 0) return;
    const top = el.offsetTop;
    const height = el.offsetHeight;
    setIndicatore((prev) =>
      prev && prev.top === top && prev.height === height ? prev : { top, height },
    );
  }, [sezioneAttiva]);

  useEffect(() => {
    if (!session) return;
    aggiornaIndicatore();
    window.addEventListener("resize", aggiornaIndicatore, { passive: true });
    return () => window.removeEventListener("resize", aggiornaIndicatore);
  }, [session, vociNav, aggiornaIndicatore]);

  useEffect(() => {
    if (!session) return;
    const ids = vociNav.map((v) => v.id);
    let rafId = 0;
    let scheduled = false;

    const aggiornaSezione = () => {
      if (performance.now() < scrollLockUntil.current) return;
      const scrollY = window.scrollY;
      if (scrollY <= 8) {
        setSezioneAttiva(ids[0] ?? "panoramica");
        return;
      }
      const doc = document.documentElement;
      const inFondo =
        doc.scrollHeight > window.innerHeight + 8 &&
        scrollY + window.innerHeight >= doc.scrollHeight - 4;
      if (inFondo) {
        for (let i = ids.length - 1; i >= 0; i--) {
          const id = ids[i]!;
          const el = document.getElementById(id);
          if (el && el.getBoundingClientRect().top < window.innerHeight) {
            setSezioneAttiva(id);
            return;
          }
        }
      }
      const soglia = Math.min(window.innerHeight * 0.25, 160);
      let attiva = ids[0] ?? "panoramica";
      for (const id of ids) {
        const el = document.getElementById(id);
        if (el && el.getBoundingClientRect().top <= soglia) {
          attiva = id;
        }
      }
      setSezioneAttiva(attiva);
    };

    const onScroll = () => {
      if (scheduled) return;
      scheduled = true;
      rafId = window.requestAnimationFrame(() => {
        scheduled = false;
        rafId = 0;
        aggiornaSezione();
      });
    };
    const sblocca = () => {
      scrollLockUntil.current = 0;
    };

    aggiornaSezione();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    window.addEventListener("wheel", sblocca, { passive: true });
    window.addEventListener("touchstart", sblocca, { passive: true });
    window.addEventListener("scrollend", sblocca, { passive: true });
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      window.removeEventListener("wheel", sblocca);
      window.removeEventListener("touchstart", sblocca);
      window.removeEventListener("scrollend", sblocca);
    };
  }, [session, vociNav]);

  function vaiASezione(e: React.MouseEvent<HTMLAnchorElement>, id: string, href: string) {
    e.preventDefault();
    setSezioneAttiva(id);
    const riduciMoto = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    const behavior: ScrollBehavior = riduciMoto ? "auto" : "smooth";
    scrollLockUntil.current = riduciMoto ? 0 : performance.now() + 850;
    if (id === "panoramica") {
      window.scrollTo?.({ top: 0, behavior });
    } else {
      document.getElementById(id)?.scrollIntoView?.({ behavior, block: "start" });
    }
    window.history.replaceState?.(null, "", href);
  }

  if (!session) return null;

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-brand-deep p-5 text-brand-deep-foreground md:flex">
        <div className="flex items-center gap-3 px-2"><Logo /><span className="font-display text-lg font-semibold">Buby Rent</span></div>
        <nav className="relative mt-10 flex flex-col gap-1 text-sm">
          {indicatore && (
            <span
              aria-hidden="true"
              className="pointer-events-none absolute inset-x-0 top-0 overflow-hidden rounded-lg bg-gradient-brand shadow-glow transition-[transform,height] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none"
              style={{
                transform: `translateY(${indicatore.top}px)`,
                height: `${indicatore.height}px`,
              }}
            >
              <span className="absolute inset-y-2 left-0 w-1 rounded-r-full bg-primary-foreground/85" />
            </span>
          )}
          {vociNav.map(({ icon: Icon, label, href, id }) => {
            const active = sezioneAttiva === id;
            return (
              <a
                key={id}
                ref={(el) => { navRefs.current[id] = el; }}
                href={href}
                aria-current={active ? "location" : undefined}
                onClick={(e) => vaiASezione(e, id, href)}
                className={`relative z-10 flex items-center gap-3 rounded-lg px-3 py-2.5 transition-[opacity,background-color,color] duration-200 motion-reduce:transition-none ${
                  active
                    ? `${indicatore ? "" : "bg-gradient-brand shadow-glow "}font-semibold text-brand-deep-foreground opacity-100`
                    : "opacity-70 hover:bg-brand-deep-foreground/10 hover:opacity-100"
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 transition-transform duration-300 motion-reduce:transition-none ${active ? "scale-110" : ""}`} />
                {label}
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
        <header id="panoramica" className="scroll-mt-8 flex flex-wrap items-end justify-between gap-4">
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
              <h2 className="text-2xl font-semibold">
                {sedeOperatoreKpi != null ? "KPI economici della sede" : "KPI economici per sede"}
              </h2>
              <span className="rounded-full bg-muted px-3 py-1 text-xs font-semibold text-muted-foreground">
                Export team DAI · {kpiRiepilogo.data?.[0]?.mese ?? ""}
              </span>
            </div>
            <div className={sedeOperatoreKpi != null ? "grid gap-4 max-w-md" : "grid gap-4 sm:grid-cols-2 xl:grid-cols-5"}>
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
                      <span className="flex items-center gap-1.5 text-muted-foreground"><Gauge className="h-3.5 w-3.5" /> Utilizzo flotta</span>
                      <span className="font-semibold">{(k.tasso_utilizzo <= 1 ? k.tasso_utilizzo * 100 : k.tasso_utilizzo).toFixed(1)}%</span>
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

        <section className="mt-6">
          <Card title="Fermi prioritari" subtitle="Veicoli da rimettere in servizio" icon={AlertTriangle}>
            {(fermi.data?.length ?? 0) > 0 ? (
              <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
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
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">Nessun veicolo fermo.</p>
            )}
          </Card>
        </section>

        <section id="flotta" className="mt-6 scroll-mt-6">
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
                          <select aria-label={`Stato ${v.targa}`} value={v.stato} disabled={cambiaStato.isPending || !puoOperativita}
                            onChange={(e) => cambiaStato.mutate({ id: v.id, stato: e.target.value })}
                            className="rounded-md border bg-background px-2 py-1 text-sm disabled:opacity-50">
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

        <section id="prenotazioni" className="mt-6 scroll-mt-6">
          <Card
            title="Prenotazioni"
            subtitle={puoOperativita ? "Elenco per sede, check-in e check-out con ispezione" : "Elenco prenotazioni per sede (sola lettura)"}
            icon={puoOperativita ? ClipboardCheck : CalendarClock}
            action={
              <div className="flex flex-wrap items-center gap-2">
                {puoOperativita && (
                  <span className="rounded-full bg-accent px-2.5 py-1 text-xs font-semibold text-accent-foreground">
                    Operatività sede
                  </span>
                )}
                <label className="flex h-9 items-center gap-2 rounded-lg border bg-background px-3 text-sm">
                  <Search className="h-4 w-4 text-muted-foreground" />
                  <input
                    value={filtroPren}
                    onChange={(e) => setFiltroPren(e.target.value)}
                    placeholder="Cerca targa, #, stato"
                    aria-label="Cerca prenotazioni"
                    className="w-40 bg-transparent outline-none"
                  />
                </label>
                <select
                  aria-label="Filtra stato prenotazioni"
                  value={filtroStatoPren}
                  onChange={(e) => setFiltroStatoPren(e.target.value)}
                  className="h-9 rounded-lg border bg-background px-3 text-sm font-medium"
                >
                  <option value="attive">Attive</option>
                  <option value="tutte">Tutte (ultime 50)</option>
                  {Object.entries(STATO_PREN).map(([k, label]) => (
                    <option key={k} value={k}>{label}</option>
                  ))}
                </select>
              </div>
            }
          >
            {prenotazioniExtra.isError && filtroStatoPren !== "attive" && (
              <p className="mb-4 rounded-lg border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive">
                {(prenotazioniExtra.error as Error).message}
              </p>
            )}
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th className="pb-3">#</th>
                    <th className="pb-3">Veicolo</th>
                    <th className="pb-3">Ritiro</th>
                    <th className="pb-3">Riconsegna</th>
                    <th className="pb-3">Stato</th>
                    {puoOperativita && <th className="pb-3 text-right">Azione</th>}
                  </tr>
                </thead>
                <tbody>
                  {prenotazioniVisibili.map((p) => {
                    const v = p.veicolo ?? data?.veicoli.find((x) => x.id === p.veicolo_id);
                    const nome = nomeVeicolo(v);
                    const inArrivo = p.stato === "richiesta" || p.stato === "confermata";
                    const inCorso = p.stato === "in_corso";
                    return (
                      <tr key={p.id} className="border-t">
                        <td className="py-3 text-muted-foreground">#{p.id}</td>
                        <td className="py-3">
                          <div className="font-display font-semibold">{targa(p.veicolo_id, v)}</div>
                          {nome && <div className="text-xs text-muted-foreground">{nome}</div>}
                        </td>
                        <td className="py-3 text-muted-foreground">{fmt(p.inizio)}</td>
                        <td className="py-3 text-muted-foreground">{fmt(p.fine)}</td>
                        <td className="py-3">
                          <span className="rounded-full bg-accent px-2.5 py-1 text-xs font-semibold text-accent-foreground">
                            {STATO_PREN[p.stato] ?? p.stato}
                          </span>
                        </td>
                        {puoOperativita && (
                          <td className="py-3 text-right">
                            {inArrivo || inCorso ? (
                              <button
                                type="button"
                                onClick={() => apriAzione(p, inArrivo ? "ritiro" : "riconsegna")}
                                className="rounded-lg bg-gradient-brand px-3 py-1.5 text-xs font-semibold text-primary-foreground shadow-glow transition hover:brightness-110"
                              >
                                {inArrivo ? "Check-in" : "Check-out"}
                              </button>
                            ) : (
                              <span className="text-xs text-muted-foreground">—</span>
                            )}
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {(filtroStatoPren === "attive" ? flotta.isLoading : prenotazioniExtra.isLoading) && (
                <p className="py-6 text-center text-sm text-muted-foreground">Caricamento…</p>
              )}
              {!(filtroStatoPren === "attive" ? flotta.isLoading : prenotazioniExtra.isLoading) && prenotazioniVisibili.length === 0 && (
                <div className="py-6 text-center text-sm text-muted-foreground">
                  <p>Nessuna prenotazione trovata per i filtri selezionati.</p>
                  {filtroStatoPren === "attive" && (
                    <button
                      type="button"
                      onClick={() => setFiltroStatoPren("tutte")}
                      className="mt-2 text-xs font-semibold text-primary underline"
                    >
                      Mostra anche concluse e annullate
                    </button>
                  )}
                </div>
              )}
            </div>
          </Card>
        </section>

        <section id="manutenzioni" className="mt-6 scroll-mt-6">
          <Card
            title="Manutenzioni"
            subtitle="Interventi programmati, in corso e completati per sede"
            icon={Wrench}
            action={
              <select
                aria-label="Filtra stato manutenzioni"
                value={filtroStatoManut}
                onChange={(e) => setFiltroStatoManut(e.target.value)}
                className="h-9 rounded-lg border bg-background px-3 text-sm font-medium"
              >
                <option value="">Tutti gli stati</option>
                {Object.entries(STATO_MANUTENZIONE).map(([k, o]) => (
                  <option key={k} value={k}>{o.label}</option>
                ))}
              </select>
            }
          >
            {puoOperativita && (
              <form
                className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-6"
                onSubmit={(e) => { e.preventDefault(); creaManutMut.mutate(); }}
              >
                <select
                  required
                  aria-label="Veicolo manutenzione"
                  value={nuovaManut.veicolo_id}
                  onChange={(e) => setNuovaManut((p) => ({ ...p, veicolo_id: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm"
                >
                  <option value="">Seleziona veicolo…</option>
                  {(data?.veicoli ?? []).map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.targa}{nomeVeicolo(v) ? ` · ${nomeVeicolo(v)}` : ""}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  required
                  maxLength={500}
                  placeholder="Descrizione intervento"
                  aria-label="Descrizione manutenzione"
                  value={nuovaManut.descrizione}
                  onChange={(e) => setNuovaManut((p) => ({ ...p, descrizione: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm xl:col-span-2"
                />
                <select
                  aria-label="Stato manutenzione"
                  value={nuovaManut.stato}
                  onChange={(e) => setNuovaManut((p) => ({ ...p, stato: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm"
                >
                  <option value="programmata">Programmata</option>
                  <option value="in_corso">In corso</option>
                </select>
                <input
                  type="datetime-local"
                  aria-label="Inizio manutenzione"
                  value={nuovaManut.inizio}
                  onChange={(e) => setNuovaManut((p) => ({ ...p, inizio: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm"
                />
                <button
                  type="submit"
                  disabled={creaManutMut.isPending}
                  className="flex items-center justify-center gap-2 rounded-lg bg-gradient-brand px-3 py-2 text-sm font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60"
                >
                  <Plus className="h-4 w-4" /> Registra
                </button>
              </form>
            )}
            {(erroreManut || manutenzioni.isError) && (
              <p role="alert" className="mb-4 rounded-lg border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive">
                {erroreManut ?? (manutenzioni.error as Error).message}
              </p>
            )}
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th className="pb-3">Veicolo</th>
                    <th className="pb-3">Descrizione</th>
                    <th className="pb-3">Inizio</th>
                    <th className="pb-3">Fine</th>
                    <th className="pb-3">Stato</th>
                    {puoOperativita && <th className="pb-3 text-right">Azione</th>}
                  </tr>
                </thead>
                <tbody>
                  {(manutenzioni.data ?? []).map((m) => {
                    const s = STATO_MANUTENZIONE[m.stato];
                    const v = m.veicolo ?? data?.veicoli.find((x) => x.id === m.veicolo_id);
                    const aperta = m.stato === "programmata" || m.stato === "in_corso";
                    return (
                      <tr key={m.id} className="border-t">
                        <td className="py-3">
                          <div className="font-display font-semibold">{targa(m.veicolo_id, v)}</div>
                          {nomeVeicolo(v) && <div className="text-xs text-muted-foreground">{nomeVeicolo(v)}</div>}
                        </td>
                        <td className="py-3">{m.descrizione}</td>
                        <td className="py-3 text-muted-foreground">{fmt(m.inizio)}</td>
                        <td className="py-3 text-muted-foreground">{fmt(m.fine)}</td>
                        <td className="py-3">
                          <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${s?.tone ?? "bg-muted"}`}>
                            {s?.label ?? m.stato}
                          </span>
                        </td>
                        {puoOperativita && (
                          <td className="py-3 text-right">
                            {aperta ? (
                              <button
                                type="button"
                                disabled={rientroServizioMut.isPending}
                                onClick={() => rientroServizioMut.mutate(m.veicolo_id)}
                                className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition hover:bg-accent disabled:opacity-50"
                              >
                                <CheckCircle2 className="h-3.5 w-3.5 text-success" /> Rientro in servizio
                              </button>
                            ) : (
                              <span className="text-xs text-muted-foreground">—</span>
                            )}
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {manutenzioni.isLoading && <p className="py-6 text-center text-sm text-muted-foreground">Caricamento…</p>}
              {!manutenzioni.isLoading && (manutenzioni.data?.length ?? 0) === 0 && (
                <p className="py-6 text-center text-sm text-muted-foreground">Nessuna manutenzione trovata per questa sede.</p>
              )}
            </div>
          </Card>
        </section>

        <section id="trasferimenti" className="mt-6 scroll-mt-6">
          <Card
            title="Trasferimenti"
            subtitle="Spostamenti veicoli tra sedi in uscita e in arrivo"
            icon={Truck}
            action={
              <select
                aria-label="Filtra stato trasferimenti"
                value={filtroStatoTrasf}
                onChange={(e) => setFiltroStatoTrasf(e.target.value)}
                className="h-9 rounded-lg border bg-background px-3 text-sm font-medium"
              >
                <option value="">Tutti gli stati</option>
                {Object.entries(STATO_TRASFERIMENTO).map(([k, o]) => (
                  <option key={k} value={k}>{o.label}</option>
                ))}
              </select>
            }
          >
            {puoOperativita && (
              <form
                className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-6"
                onSubmit={(e) => { e.preventDefault(); creaTrasfMut.mutate(); }}
              >
                <select
                  required
                  aria-label="Veicolo trasferimento"
                  value={nuovoTrasf.veicolo_id}
                  onChange={(e) => setNuovoTrasf((p) => ({ ...p, veicolo_id: e.target.value, sede_destinazione_id: "" }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm"
                >
                  <option value="">Seleziona veicolo…</option>
                  {(data?.veicoli ?? []).map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.targa}{nomeVeicolo(v) ? ` · ${nomeVeicolo(v)}` : ""}
                    </option>
                  ))}
                </select>
                <select
                  required
                  aria-label="Sede destinazione trasferimento"
                  value={nuovoTrasf.sede_destinazione_id}
                  onChange={(e) => setNuovoTrasf((p) => ({ ...p, sede_destinazione_id: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm"
                >
                  <option value="">Sede destinazione…</option>
                  {tutteLeSedi
                    .filter((s) => s.id !== (veicoloTrasfSelezionato?.sede_id ?? sedeEffettiva))
                    .map((s) => (
                      <option key={s.id} value={s.id}>{s.nome}</option>
                    ))}
                </select>
                <select
                  aria-label="Stato trasferimento"
                  value={nuovoTrasf.stato}
                  onChange={(e) => setNuovoTrasf((p) => ({ ...p, stato: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm"
                >
                  <option value="programmato">Programmato</option>
                  <option value="in_corso">In corso</option>
                </select>
                <input
                  type="text"
                  maxLength={500}
                  placeholder="Note (facoltative)"
                  aria-label="Note trasferimento"
                  value={nuovoTrasf.note}
                  onChange={(e) => setNuovoTrasf((p) => ({ ...p, note: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm xl:col-span-2"
                />
                <button
                  type="submit"
                  disabled={creaTrasfMut.isPending}
                  className="flex items-center justify-center gap-2 rounded-lg bg-gradient-brand px-3 py-2 text-sm font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60"
                >
                  <Plus className="h-4 w-4" /> Programma
                </button>
              </form>
            )}
            {(erroreTrasf || trasferimenti.isError) && (
              <p role="alert" className="mb-4 rounded-lg border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive">
                {erroreTrasf ?? (trasferimenti.error as Error).message}
              </p>
            )}
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th className="pb-3">Veicolo</th>
                    <th className="pb-3">Tratta</th>
                    <th className="pb-3">Inizio</th>
                    <th className="pb-3">Note</th>
                    <th className="pb-3">Stato</th>
                    {puoOperativita && <th className="pb-3 text-right">Azioni</th>}
                  </tr>
                </thead>
                <tbody>
                  {(trasferimenti.data ?? []).map((t) => {
                    const s = STATO_TRASFERIMENTO[t.stato];
                    const v = t.veicolo ?? data?.veicoli.find((x) => x.id === t.veicolo_id);
                    const gestibile =
                      puoOperativita &&
                      (t.stato === "programmato" || t.stato === "in_corso") &&
                      (session.user.ruolo === "admin" || t.sede_origine_id === session.user.sede_id);
                    return (
                      <tr key={t.id} className="border-t">
                        <td className="py-3">
                          <div className="font-display font-semibold">{targa(t.veicolo_id, v)}</div>
                          {nomeVeicolo(v) && <div className="text-xs text-muted-foreground">{nomeVeicolo(v)}</div>}
                        </td>
                        <td className="py-3 font-medium">
                          {sede(t.sede_origine_id)} → {sede(t.sede_destinazione_id)}
                        </td>
                        <td className="py-3 text-muted-foreground">{fmt(t.inizio)}</td>
                        <td className="py-3 text-muted-foreground">{t.note ?? "—"}</td>
                        <td className="py-3">
                          <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${s?.tone ?? "bg-muted"}`}>
                            {s?.label ?? t.stato}
                          </span>
                        </td>
                        {puoOperativita && (
                          <td className="py-3 text-right">
                            {gestibile ? (
                              <div className="flex justify-end gap-1.5">
                                {t.stato === "programmato" && (
                                  <button
                                    type="button"
                                    disabled={statoTrasfMut.isPending}
                                    onClick={() => statoTrasfMut.mutate({ id: t.id, stato: "in_corso" })}
                                    className="rounded-md border px-2 py-1 text-xs font-semibold transition hover:bg-accent disabled:opacity-50"
                                  >
                                    Avvia
                                  </button>
                                )}
                                <button
                                  type="button"
                                  disabled={statoTrasfMut.isPending}
                                  onClick={() => statoTrasfMut.mutate({ id: t.id, stato: "completato" })}
                                  className="rounded-md bg-gradient-brand px-2.5 py-1 text-xs font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-50"
                                >
                                  Completa
                                </button>
                                <button
                                  type="button"
                                  disabled={statoTrasfMut.isPending}
                                  onClick={() => statoTrasfMut.mutate({ id: t.id, stato: "annullato" })}
                                  className="rounded-md border px-2 py-1 text-xs font-semibold text-destructive transition hover:bg-destructive/10 disabled:opacity-50"
                                >
                                  Annulla
                                </button>
                              </div>
                            ) : (
                              <span className="text-xs text-muted-foreground">—</span>
                            )}
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {trasferimenti.isLoading && <p className="py-6 text-center text-sm text-muted-foreground">Caricamento…</p>}
              {!trasferimenti.isLoading && (trasferimenti.data?.length ?? 0) === 0 && (
                <p className="py-6 text-center text-sm text-muted-foreground">Nessun trasferimento trovato per questa sede.</p>
              )}
            </div>
          </Card>
        </section>

        <section id="segnalazioni" className="mt-6 scroll-mt-6">
          <Card
            title="Segnalazioni e classificazioni ML"
            subtitle="Ricerca testuale (full-text) e revisione delle classificazioni automatiche DAI"
            icon={AlertCircle}
            action={
              <div className="flex flex-wrap items-center gap-2">
                <label className="flex h-9 items-center gap-2 rounded-lg border bg-background px-3 text-sm">
                  <Search className="h-4 w-4 text-muted-foreground" />
                  <input
                    value={ricercaSeg}
                    onChange={(e) => setRicercaSeg(e.target.value)}
                    placeholder="Cerca nel testo (?q=)"
                    aria-label="Cerca segnalazioni"
                    className="w-44 bg-transparent outline-none"
                  />
                </label>
                <select
                  aria-label="Filtra categoria segnalazioni"
                  value={filtroCatSeg}
                  onChange={(e) => setFiltroCatSeg(e.target.value)}
                  className="h-9 rounded-lg border bg-background px-3 text-sm font-medium"
                >
                  <option value="">Tutte le categorie</option>
                  <option value="danno">Danno</option>
                  <option value="guasto">Guasto</option>
                  <option value="altro">Altro</option>
                </select>
                <label className="flex items-center gap-1.5 rounded-lg border bg-background px-3 py-1.5 text-xs font-medium">
                  <input
                    type="checkbox"
                    checked={soloPendingSeg}
                    onChange={(e) => setSoloPendingSeg(e.target.checked)}
                    aria-label="Solo classificazioni ML da validare"
                  />
                  Solo da validare ML
                </label>
              </div>
            }
          >
            {(erroreSeg || segnalazioni.isError) && (
              <p role="alert" className="mb-4 rounded-lg border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive">
                {erroreSeg ?? (segnalazioni.error as Error).message}
              </p>
            )}
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th className="pb-3">Veicolo</th>
                    <th className="pb-3">Messaggio / Sintesi</th>
                    <th className="pb-3">Categoria & ML</th>
                    <th className="pb-3">Data</th>
                    <th className="pb-3 text-right">Validazione ML</th>
                  </tr>
                </thead>
                <tbody>
                  {(segnalazioni.data ?? []).map((s) => {
                    const v = s.veicolo ?? (s.veicolo_id != null ? data?.veicoli.find((x) => x.id === s.veicolo_id) : undefined);
                    const cls = s.classificazione;
                    const sintesi = typeof cls?.features_estratte?.["sintesi"] === "string" ? String(cls.features_estratte["sintesi"]) : null;
                    const catDet = typeof cls?.features_estratte?.["categoria_dettagliata"] === "string" ? String(cls.features_estratte["categoria_dettagliata"]) : null;
                    const bozza = bozzeVal[s.id] ?? {
                      categoria: cls?.categoria_prevista ?? s.categoria,
                      urgenza: cls?.urgenza_prevista ?? "media",
                    };
                    return (
                      <tr key={s.id} className="border-t align-top">
                        <td className="py-3 pr-3">
                          <div className="font-display font-semibold">{s.veicolo_id != null ? targa(s.veicolo_id, v) : "—"}</div>
                          {nomeVeicolo(v) && <div className="text-xs text-muted-foreground">{nomeVeicolo(v)}</div>}
                          {s.canale && <div className="text-xs text-muted-foreground">{s.canale}</div>}
                        </td>
                        <td className="py-3 pr-4 max-w-md">
                          {s.oggetto && <div className="font-medium">{s.oggetto}</div>}
                          {sintesi && <div className="text-xs font-medium text-primary">{sintesi}</div>}
                          <p className="mt-0.5 text-xs text-muted-foreground line-clamp-2">{s.testo}</p>
                        </td>
                        <td className="py-3 pr-3">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="rounded-full bg-accent px-2.5 py-0.5 text-xs font-semibold text-accent-foreground">
                              {s.categoria}
                            </span>
                            {cls && (
                              <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                                cls.urgenza_prevista === "alta" || cls.urgenza_prevista === "critica"
                                  ? "bg-destructive/12 text-destructive"
                                  : cls.urgenza_prevista === "media"
                                    ? "bg-warning/15 text-accent-foreground"
                                    : "bg-muted text-muted-foreground"
                              }`}>
                                {cls.urgenza_prevista}
                              </span>
                            )}
                          </div>
                          {cls && (
                            <div className="mt-1 text-xs text-muted-foreground">
                              {catDet ? `${catDet} · ` : ""}{Math.round(cls.confidence_score * 100)}% conf.
                            </div>
                          )}
                        </td>
                        <td className="py-3 pr-3 text-xs text-muted-foreground whitespace-nowrap">{fmt(s.creato_il)}</td>
                        <td className="py-3 text-right">
                          {!cls ? (
                            <span className="text-xs text-muted-foreground">—</span>
                          ) : cls.validato_il != null ? (
                            <span className="inline-flex items-center gap-1 rounded-full bg-success/12 px-2.5 py-1 text-xs font-semibold text-success">
                              <CheckCircle2 className="h-3.5 w-3.5" /> Validata ({cls.categoria_reale ?? s.categoria})
                            </span>
                          ) : puoOperativita ? (
                            <div className="flex flex-wrap justify-end gap-1.5">
                              <select
                                aria-label={`Categoria reale segnalazione ${s.id}`}
                                value={bozza.categoria}
                                onChange={(e) => setBozzeVal((prev) => ({ ...prev, [s.id]: { ...bozza, categoria: e.target.value } }))}
                                className="rounded-md border bg-background px-2 py-1 text-xs"
                              >
                                <option value="danno">danno</option>
                                <option value="guasto">guasto</option>
                                <option value="altro">altro</option>
                              </select>
                              <select
                                aria-label={`Urgenza reale segnalazione ${s.id}`}
                                value={bozza.urgenza}
                                onChange={(e) => setBozzeVal((prev) => ({ ...prev, [s.id]: { ...bozza, urgenza: e.target.value } }))}
                                className="rounded-md border bg-background px-2 py-1 text-xs"
                              >
                                <option value="bassa">bassa</option>
                                <option value="media">media</option>
                                <option value="alta">alta</option>
                              </select>
                              <button
                                type="button"
                                disabled={validaClassifMut.isPending}
                                onClick={() => validaClassifMut.mutate({ segId: s.id, categoria: bozza.categoria, urgenza: bozza.urgenza })}
                                className="rounded-md bg-gradient-brand px-2.5 py-1 text-xs font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-50"
                              >
                                Valida
                              </button>
                            </div>
                          ) : (
                            <span className="rounded-full bg-muted px-2.5 py-1 text-xs text-muted-foreground">In attesa</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {segnalazioni.isLoading && <p className="py-6 text-center text-sm text-muted-foreground">Caricamento…</p>}
              {!segnalazioni.isLoading && (segnalazioni.data?.length ?? 0) === 0 && (
                <p className="py-6 text-center text-sm text-muted-foreground">Nessuna segnalazione trovata per i filtri selezionati.</p>
              )}
            </div>
          </Card>
        </section>

        <section id="comunicazioni" className="mt-6 scroll-mt-6">
          <Card
            title="Comunicazioni interne"
            subtitle={puoOperativita ? "Note operative cifrate tra sedi e presa in carico" : "Note operative tra sedi (sola lettura)"}
            icon={MessageSquare}
          >
            {puoOperativita && (
              <form
                className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-6"
                onSubmit={(e) => { e.preventDefault(); creaComMut.mutate(); }}
              >
                <input
                  type="text"
                  required
                  maxLength={2000}
                  placeholder="Nuova nota operativa interna…"
                  aria-label="Testo comunicazione interna"
                  value={nuovaCom.testo}
                  onChange={(e) => setNuovaCom((p) => ({ ...p, testo: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm xl:col-span-3"
                />
                <select
                  aria-label="Veicolo comunicazione interna"
                  value={nuovaCom.veicolo_id}
                  onChange={(e) => setNuovaCom((p) => ({ ...p, veicolo_id: e.target.value }))}
                  className="rounded-lg border bg-background px-3 py-2 text-sm"
                >
                  <option value="">Veicolo (facoltativo)</option>
                  {(data?.veicoli ?? []).map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.targa}{nomeVeicolo(v) ? ` · ${nomeVeicolo(v)}` : ""}
                    </option>
                  ))}
                </select>
                {session.user.ruolo === "admin" ? (
                  <select
                    aria-label="Assegna comunicazione a operatore"
                    value={nuovaCom.assegnato_a_id}
                    onChange={(e) => setNuovaCom((p) => ({ ...p, assegnato_a_id: e.target.value }))}
                    className="rounded-lg border bg-background px-3 py-2 text-sm"
                  >
                    <option value="">Non assegnata</option>
                    {(operatori.data ?? [])
                      .filter((op) => sedeEffettiva == null || op.sede_id === sedeEffettiva)
                      .map((op) => (
                        <option key={op.id} value={op.id}>{op.email}</option>
                      ))}
                  </select>
                ) : (
                  <label className="flex items-center gap-2 rounded-lg border bg-background px-3 py-2 text-xs font-medium">
                    <input
                      type="checkbox"
                      checked={nuovaCom.assegnato_a_id === String(session.user.id)}
                      onChange={(e) => setNuovaCom((p) => ({ ...p, assegnato_a_id: e.target.checked ? String(session.user.id) : "" }))}
                    />
                    Assegna a me
                  </label>
                )}
                <button
                  type="submit"
                  disabled={creaComMut.isPending}
                  className="flex items-center justify-center gap-2 rounded-lg bg-gradient-brand px-3 py-2 text-sm font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60"
                >
                  <Plus className="h-4 w-4" /> Invia nota
                </button>
              </form>
            )}
            {(erroreCom || comunicazioni.isError) && (
              <p role="alert" className="mb-4 rounded-lg border border-destructive/30 bg-destructive/8 px-3 py-2 text-sm text-destructive">
                {erroreCom ?? (comunicazioni.error as Error).message}
              </p>
            )}
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th className="pb-3">Nota</th>
                    <th className="pb-3">Sede / Veicolo</th>
                    <th className="pb-3">Stato</th>
                    <th className="pb-3">Data</th>
                    {puoOperativita && <th className="pb-3 text-right">Assegnazione</th>}
                  </tr>
                </thead>
                <tbody>
                  {(comunicazioni.data ?? []).map((c) => {
                    const operatoreAssegnato = operatori.data?.find((op) => op.id === c.assegnato_a_id);
                    const operatoriCompatibili = (operatori.data ?? []).filter(
                      (op) => c.sede_id == null || op.sede_id === c.sede_id,
                    );
                    return (
                      <tr key={c.id} className="border-t">
                        <td className="py-3 pr-4">{c.testo}</td>
                        <td className="py-3 pr-3 text-xs text-muted-foreground">
                          <div>{c.sede_id != null ? sede(c.sede_id) : "Non smistata"}</div>
                          {c.veicolo_id != null && <div className="font-medium text-foreground">{targa(c.veicolo_id)}</div>}
                        </td>
                        <td className="py-3 pr-3">
                          <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                            c.stato === "presa_in_carico" ? "bg-success/12 text-success" : "bg-info/12 text-info"
                          }`}>
                            {c.stato === "presa_in_carico" ? "Presa in carico" : "Aperta"}
                          </span>
                          {c.assegnato_a_id != null && (
                            <div className="mt-1 text-xs text-muted-foreground">
                              {c.assegnato_a_id === session.user.id
                                ? "Assegnata a te"
                                : operatoreAssegnato?.email ?? `Operatore #${c.assegnato_a_id}`}
                            </div>
                          )}
                        </td>
                        <td className="py-3 pr-3 text-xs text-muted-foreground whitespace-nowrap">{fmt(c.creato_il)}</td>
                        {puoOperativita && (
                          <td className="py-3 text-right">
                            {session.user.ruolo === "admin" ? (
                              <select
                                aria-label={`Assegnatario comunicazione ${c.id}`}
                                value={c.assegnato_a_id ?? ""}
                                disabled={assegnaComMut.isPending}
                                onChange={(e) =>
                                  assegnaComMut.mutate({
                                    id: c.id,
                                    assegnatoAId: e.target.value ? Number(e.target.value) : null,
                                  })
                                }
                                className="rounded-md border bg-background px-2 py-1 text-xs"
                              >
                                <option value="">Non assegnata</option>
                                {operatoriCompatibili.map((op) => (
                                  <option key={op.id} value={op.id}>{op.email}</option>
                                ))}
                              </select>
                            ) : c.assegnato_a_id === session.user.id ? (
                              <button
                                type="button"
                                disabled={assegnaComMut.isPending}
                                onClick={() => assegnaComMut.mutate({ id: c.id, assegnatoAId: null })}
                                className="rounded-md border px-2.5 py-1 text-xs font-semibold transition hover:bg-accent disabled:opacity-50"
                              >
                                Rilascia
                              </button>
                            ) : (
                              <button
                                type="button"
                                disabled={assegnaComMut.isPending}
                                onClick={() => assegnaComMut.mutate({ id: c.id, assegnatoAId: session.user.id })}
                                className="rounded-md bg-gradient-brand px-2.5 py-1 text-xs font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-50"
                              >
                                Prendi in carico
                              </button>
                            )}
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {comunicazioni.isLoading && <p className="py-6 text-center text-sm text-muted-foreground">Caricamento…</p>}
              {!comunicazioni.isLoading && (comunicazioni.data?.length ?? 0) === 0 && (
                <p className="py-6 text-center text-sm text-muted-foreground">Nessuna comunicazione interna presente.</p>
              )}
            </div>
          </Card>
        </section>

        {isStaffMfa && (
          <section id="sicurezza" className="mt-6 scroll-mt-6">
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
          <section id="utenti" className="mt-6 scroll-mt-6">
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
