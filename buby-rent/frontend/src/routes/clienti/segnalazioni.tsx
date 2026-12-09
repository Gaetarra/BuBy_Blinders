import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { Fragment, useEffect, useState, type FormEvent } from "react";
import { AlertCircle, ChevronLeft, Loader2, Mail, MapPin, MessageSquare, Send, ShieldCheck, Truck, Bike, Car, Camera, Image, X, Settings, Sparkles, FileText, Wrench, Car as CarIcon, Calendar, Check, ArrowLeft, Search, History, type LucideIcon } from "lucide-react";
import { createSegnalazione, getMyPrenotazioni, getVeicoliDisponibili, type VeicoloDisponibile, type SegnalazioneOut } from "@/lib/api";
import { readSession, clearSession, type Session } from "@/lib/session";
import { TIPO, SEDE_LABELS } from "@/lib/labels";
import { Logo } from "../index";

export const Route = createFileRoute("/clienti/segnalazioni")({
  head: () => ({
    meta: [
      { title: "Segnala un danno · Buby Rent" },
      { name: "description", content: "Segnala danni o problemi sui veicoli Buby Rent. Carica foto e descrizioni per una gestione rapida." },
      { property: "og:title", content: "Segnala un danno · Buby Rent" },
      { property: "og:description", content: "Segnalazione danni e guasti veicoli." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: SegnalazioniPage,
});

const CATEGORIE = [
  { value: "danno", label: "Danno alla carrozzeria", icon: "TOOL", description: "Graffi, ammaccature, vetri rotti, specchietti" },
  { value: "guasto", label: "Guasto meccanico/elettrico", icon: "SETTINGS", description: "Motore, batteria, freni, luci, climatizzatore" },
  { value: "pulizia", label: "Pulizia/igiene", icon: "SPARKLES", description: "Interni sporchi, cattivi odori, macchie" },
  { value: "altro", label: "Altro problema", icon: "FILE_TEXT", description: "Accessori mancanti, pneumatici, altro" },
];

const CATEGORY_ICONS: Record<string, LucideIcon> = {
  TOOL: Wrench,
  SETTINGS: Settings,
  SPARKLES: Sparkles,
  FILE_TEXT: FileText,
};

function getCategoryIcon(iconKey: string): LucideIcon {
  return CATEGORY_ICONS[iconKey] || Wrench;
}

const TIPO_ICONS: Record<string, LucideIcon> = {
  auto: Car,
  furgone: Truck,
  ebike: Bike,
};

function getTipoIcon(tipo: string | undefined): LucideIcon {
  return (tipo && TIPO_ICONS[tipo]) || Car;
}

const TIPO_LABELS: Record<string, string> = {
  auto: "Auto",
  furgone: "Furgone",
  ebike: "E-bike",
};

function TipoIcon({ tipo, className }: { tipo: string | undefined; className?: string }) {
  const I = getTipoIcon(tipo);
  return <I className={className} />;
}

function CategoryIcon({ iconKey, className }: { iconKey: string; className?: string }) {
  const I = getCategoryIcon(iconKey);
  return <I className={className} />;
}

const URGENZE = [
  { value: "bassa", label: "Bassa - Estetico, non impedisce l'uso", color: "bg-success/12 text-success" },
  { value: "media", label: "Media - Funzionale, da risolvere presto", color: "bg-warning/12 text-accent-foreground" },
  { value: "alta", label: "Alta - Sicurezza compromessa, veicolo fermo", color: "bg-destructive/12 text-destructive" },
];

function SegnalazioniPage() {
  const navigate = useNavigate({ from: "/clienti/segnalazioni" });
  const [session, setSession] = useState<Session | null>(null);
  const [step, setStep] = useState<"veicolo" | "dettagli" | "anteprima">("veicolo");
  const [veicoli, setVeicoli] = useState<{ id: number; targa: string; tipo: string; sede_id: number }[]>([]);
  const [veicoloSelezionato, setVeicoloSelezionato] = useState<number | null>(null);
  const [formData, setFormData] = useState({
    categoria: "danno",
    urgenza: "media",
    testo: "",
    foto: [] as File[],
  });
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [segnalazioniStorico, setSegnalazioniStorico] = useState<SegnalazioneOut[]>([]);

  useEffect(() => {
    const s = readSession();
    if (!s) navigate({ to: "/clienti/login" });
    else setSession(s);
  }, [navigate]);

  useEffect(() => {
    if (!session) return;
    loadVeicoli();
    loadStorico();
  }, [session]);

  async function loadVeicoli() {
    try {
      // Get vehicles from recent rentals to associate with damage report
      const prenotazioni = await getMyPrenotazioni(session!.token);
      const veicoliIds = [...new Set(prenotazioni.map((p) => p.veicolo_id).filter(Boolean))];
      const apiUrl = import.meta.env["VITE_API_URL"] || "http://localhost:8000";
      const veicoliData = await Promise.all(
        veicoliIds.map((id) => fetch(`${apiUrl}/veicoli/${id}`, {
          headers: { Authorization: `Bearer ${session!.token}` },
        }).then((r) => r.ok ? r.json() : null))
      );
      setVeicoli(veicoliData.filter((v): v is { id: number; targa: string; tipo: string; sede_id: number } => v !== null));
    } catch {
      // Fallback: load all available vehicles
      try {
        const data = await getVeicoliDisponibili(session!.token, {
          sede_id: 1,
          da: new Date().toISOString().split("T")[0] ?? "",
          a: new Date(Date.now() + 86400000).toISOString().split("T")[0] ?? "",
        });
        setVeicoli(data.map((v) => ({ id: v.id, targa: v.targa, tipo: v.tipo, sede_id: v.sede_id })));
      } catch {
        // Ignore
      }
    }
  }

  async function loadStorico() {
    try {
      const prenotazioni = await getMyPrenotazioni(session!.token);
      const veicoliIds = [...new Set(prenotazioni.map((p) => p.veicolo_id).filter(Boolean))];
      // We don't have a direct endpoint for client segnalazioni, so we'll skip for now
      setSegnalazioniStorico([]);
    } catch {
      setSegnalazioniStorico([]);
    }
  }

  function selectVeicolo(id: number) {
    setVeicoloSelezionato(id);
    setStep("dettagli");
  }

  function handleCategoryChange(categoria: string) {
    setFormData((prev) => ({ ...prev, categoria }));
  }

  function handleUrgencyChange(urgenza: string) {
    setFormData((prev) => ({ ...prev, urgenza }));
  }

  function handleTestoChange(testo: string) {
    setFormData((prev) => ({ ...prev, testo }));
  }

  function handleFileChange(e: import("react").ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files || []);
    const validFiles = files.filter((f) => f.type.startsWith("image/") && f.size <= 5 * 1024 * 1024);
    if (validFiles.length !== files.length) {
      setError("Alcuni file non sono immagini valide o superano 5MB");
    }
    setFormData((prev) => ({ ...prev, foto: [...prev.foto, ...validFiles].slice(0, 5) }));
  }

  function removeFoto(index: number) {
    setFormData((prev) => ({ ...prev, foto: prev.foto.filter((_, i) => i !== index) }));
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!veicoloSelezionato || !formData.testo.trim()) {
      setError("Seleziona un veicolo e descrivi il problema");
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      await createSegnalazione(session!.token, {
        veicolo_id: veicoloSelezionato,
        categoria: formData.categoria,
        testo: formData.testo.trim(),
      });
      setSuccess(true);
      setFormData({ categoria: "danno", urgenza: "media", testo: "", foto: [] });
      setVeicoloSelezionato(null);
      setStep("veicolo");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Errore invio segnalazione");
    } finally {
      setSubmitting(false);
    }
  }

  function getCategoriaConfig(cat: string) {
    return CATEGORIE.find((c) => c.value === cat) ?? CATEGORIE[0]!;
  }

  function getUrgenzaConfig(urg: string) {
    return URGENZE.find((u) => u.value === urg) ?? URGENZE[1]!;
  }

  if (!session) return null;

  return (
    <div className="flex min-h-screen bg-background">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-brand-deep p-5 text-brand-deep-foreground md:flex">
        <div className="flex items-center gap-3 px-2"><Logo /><span className="font-display text-lg font-semibold">Buby Rent</span></div>
        <nav className="mt-10 space-y-1 text-sm">
          <a href="/clienti/veicoli" className="flex items-center gap-3 rounded-lg px-3 py-2.5 transition opacity-70 hover:bg-brand-deep-foreground/10 hover:opacity-100">
            <CarIcon className="h-4 w-4" /> Cerca veicoli
          </a>
          <a href="/clienti/prenotazioni" className="flex items-center gap-3 rounded-lg px-3 py-2.5 transition opacity-70 hover:bg-brand-deep-foreground/10 hover:opacity-100">
            <Calendar className="h-4 w-4" /> Le mie prenotazioni
          </a>
          <a href="/clienti/segnalazioni" className="flex items-center gap-3 rounded-lg bg-gradient-brand font-semibold shadow-glow px-3 py-2.5 transition">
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
            <p className="text-sm text-muted-foreground">{new Date().toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" })}</p>
            <h1 className="text-3xl font-semibold">Segnala un danno o problema</h1>
          </div>
          <div className="flex items-center gap-3">
            <span className="rounded-full bg-secondary/10 px-3 py-1 text-xs font-semibold text-secondary">
              {session.user.email}
            </span>
          </div>
        </header>

        {success && (
          <div className="mb-6 rounded-xl border border-success/30 bg-success/8 p-4 text-sm text-success flex items-center gap-2">
            <Check className="h-5 w-5 shrink-0" />
            <div>
              <p className="font-semibold">Segnalazione inviata con successo!</p>
              <p className="text-sm opacity-80">Il nostro team la prenderà in carico al più presto. Riceverai aggiornamenti via email.</p>
            </div>
            <button onClick={() => { setSuccess(false); setStep("veicolo"); }} className="ml-auto px-3 py-1 rounded text-sm font-semibold text-success hover:bg-success/10">
              Nuova segnalazione
            </button>
          </div>
        )}

        {error && (
          <div className="mb-6 rounded-xl border border-destructive/30 bg-destructive/8 p-4 text-sm text-destructive flex items-center gap-2">
            <AlertCircle className="h-5 w-5 shrink-0" /> {error}
          </div>
        )}

        {/* Progress Steps */}
        <div className="mb-8 flex items-center gap-2">
          {["veicolo", "dettagli", "anteprima"].map((s, i) => (
            <Fragment key={s}>
              <div className={`flex items-center gap-2 ${step === s ? "text-primary" : i < ["veicolo", "dettagli", "anteprima"].indexOf(step) ? "text-success" : "text-muted-foreground"}`}>
                <div className={`h-8 w-8 rounded-full flex items-center justify-center text-sm font-semibold ${step === s ? "bg-primary text-primary-foreground" : i < ["veicolo", "dettagli", "anteprima"].indexOf(step) ? "bg-success text-success-foreground" : "bg-muted text-muted-foreground"}`}>
                  {i + 1}
                </div>
                <span className="hidden sm:inline font-medium text-sm">{["Veicolo", "Dettagli", "Anteprima"][i]}</span>
              </div>
              {i < 2 && <div className="flex-1 h-px bg-muted" />}
            </Fragment>
          ))}
        </div>

        {step === "veicolo" && (
          <div className="max-w-2xl mx-auto">
            <div className="text-center mb-8">
              <h2 className="text-2xl font-semibold mb-2">Seleziona il veicolo</h2>
              <p className="text-muted-foreground">Scegli il veicolo su cui hai riscontrato il problema</p>
            </div>

            {veicoli.length === 0 ? (
              <div className="rounded-2xl border bg-card p-12 text-center">
                <CarIcon className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
                <h3 className="text-xl font-semibold mb-2">Nessun veicolo recente</h3>
                <p className="text-muted-foreground mb-6">Non hai prenotazioni recenti da cui selezionare un veicolo.</p>
                <a href="/clienti/veicoli" className="inline-flex items-center gap-2 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow px-5 py-2.5 transition hover:brightness-110">
                  <Search className="h-4 w-4" /> Prenota un veicolo
                </a>
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {veicoli.map((v) => (
                  <button
                    key={v.id}
                    onClick={() => selectVeicolo(v.id)}
                    className={`relative rounded-2xl border p-5 shadow-card transition hover:shadow-lg ${veicoloSelezionato === v.id ? "border-primary bg-primary/5" : "hover:border-primary/50"}`}
                  >
                    {veicoloSelezionato === v.id && (
                      <div className="absolute top-2 right-2 rounded-full bg-primary text-primary-foreground p-1.5">
                        <Check className="h-4 w-4" />
                      </div>
                    )}
                    <div className="flex items-center gap-3 mb-3">
                      <TipoIcon tipo={v.tipo} className="h-8 w-8 text-primary" />
                      <div>
                        <p className="font-display font-semibold text-lg">{v.targa}</p>
                        <p className="text-sm text-muted-foreground">{TIPO_LABELS[v.tipo]}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 text-sm text-muted-foreground">
                      <MapPin className="h-4 w-4" />
                      <span>{SEDE_LABELS[v.sede_id] ?? `Sede ${v.sede_id}`}</span>
                    </div>
                    <div className="mt-4 w-full rounded-lg border bg-muted/50 px-3 py-2 text-center text-sm font-medium transition hover:bg-primary/10 border-primary/20">
                      Seleziona
                    </div>
                  </button>
                ))}
              </div>
            )}

            <div className="mt-6 text-center">
              <button
                onClick={() => navigate({ to: "/clienti/veicoli", search: { sede_id: undefined, da: undefined, a: undefined, tipo: undefined } })}
                className="px-4 py-2 rounded-lg border text-sm font-medium hover:bg-accent"
              >
                Non trovi il veicolo? Cerca tra tutti
              </button>
            </div>
          </div>
        )}

        {step === "dettagli" && (
          <div className="max-w-2xl mx-auto">
            <div className="mb-8">
              <h2 className="text-2xl font-semibold mb-2">Descrivi il problema</h2>
              <p className="text-muted-foreground">Più dettagli fornisci, più veloce sarà l'intervento</p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-6">
              {/* Vehicle Summary */}
              {veicoloSelezionato && (
                <div className="rounded-2xl border bg-primary/5 p-4">
                  <p className="text-xs text-muted-foreground mb-1">Veicolo selezionato</p>
                  <div className="flex items-center gap-3">
                    <TipoIcon tipo={veicoli.find((v) => v.id === veicoloSelezionato)?.tipo} className="h-8 w-8 text-primary" />
                    <div>
                      <p className="font-semibold">{veicoli.find((v) => v.id === veicoloSelezionato)?.targa}</p>
                      <p className="text-sm text-muted-foreground">{(() => { const s = veicoli.find((v) => v.id === veicoloSelezionato)?.sede_id; return (s != null && SEDE_LABELS[s]) || (s != null ? `Sede ${s}` : "-"); })()}</p>
                    </div>
                  </div>
                </div>
              )}

              {/* Category */}
              <fieldset>
                <legend className="text-sm font-medium mb-3">Categoria <span className="text-destructive">*</span></legend>
                <div className="grid gap-3 sm:grid-cols-2">
                  {CATEGORIE.map((cat) => (
                    <label
                      key={cat.value}
                      className={`relative rounded-xl border p-4 transition cursor-pointer ${formData.categoria === cat.value ? "border-primary bg-primary/5" : "hover:border-primary/50"}`}
                    >
                      <input type="radio" name="categoria" value={cat.value} checked={formData.categoria === cat.value} onChange={() => handleCategoryChange(cat.value)} className="sr-only" />
                      <div className="flex items-start gap-3">
                        <CategoryIcon iconKey={cat.icon} className="h-8 w-8 text-primary" />
                        <div>
                          <p className="font-semibold">{cat.label}</p>
                          <p className="text-xs text-muted-foreground">{cat.description}</p>
                        </div>
                      </div>
                      {formData.categoria === cat.value && (
                        <div className="absolute top-2 right-2 rounded-full bg-primary text-primary-foreground p-1">
                          <Check className="h-4 w-4" />
                        </div>
                      )}
                    </label>
                  ))}
                </div>
              </fieldset>

              {/* Urgency */}
              <fieldset>
                <legend className="text-sm font-medium mb-3">Urgenza <span className="text-destructive">*</span></legend>
                <div className="grid gap-3 sm:grid-cols-3">
                  {URGENZE.map((u) => (
                    <label
                      key={u.value}
                      className={`relative rounded-xl border p-4 transition cursor-pointer text-center ${formData.urgenza === u.value ? "border-primary bg-primary/5" : "hover:border-primary/50"}`}
                    >
                      <input type="radio" name="urgenza" value={u.value} checked={formData.urgenza === u.value} onChange={() => handleUrgencyChange(u.value)} className="sr-only" />
                      <p className="text-sm font-semibold mb-1">{u.label.split(" - ")[0]}</p>
                      <p className="text-xs text-muted-foreground">{u.label.split(" - ")[1]}</p>
                      <div className={`mt-2 inline-block px-2 py-0.5 rounded-full text-xs font-semibold ${u.color}`}>
                        {u.value.toUpperCase()}
                      </div>
                      {formData.urgenza === u.value && (
                        <div className="absolute top-2 right-2 rounded-full bg-primary text-primary-foreground p-1">
                          <Check className="h-4 w-4" />
                        </div>
                      )}
                    </label>
                  ))}
                </div>
              </fieldset>

              {/* Description */}
              <div>
                <label className="block text-sm font-medium mb-2">Descrizione del problema <span className="text-destructive">*</span></label>
                <textarea
                  required
                  value={formData.testo}
                  onChange={(e) => handleTestoChange(e.target.value)}
                  placeholder="Descrivi dettagliatamente il problema: posizione, entità, quando l'hai notato, circostanze..."
                  rows={5}
                  className="w-full rounded-lg border bg-background px-3 py-3 text-sm resize-none placeholder:text-muted-foreground/60 focus:border-primary focus:ring-2 focus:ring-primary/20"
                />
                <p className="mt-1 text-xs text-muted-foreground">Includi: posizione esatta (es. "portiera anteriore destra"), tipo di danno, quando è successo, foto se possibile.</p>
              </div>

              {/* Photos */}
              <div>
                <label className="block text-sm font-medium mb-2">Foto (opzionale, max 5, 5MB cadauna)</label>
                <input type="file" accept="image/*" multiple onChange={handleFileChange} className="sr-only" id="foto-input" />
                <label htmlFor="foto-input" className="w-full rounded-lg border-2 border-dashed border-muted/50 p-8 text-center transition hover:border-primary/50 hover:bg-primary/5 cursor-pointer">
                  <Camera className="h-10 w-10 mx-auto text-muted-foreground mb-2" />
                  <p className="text-sm text-muted-foreground">Clicca o trascina le foto qui</p>
                  <p className="text-xs text-muted-foreground/60 mt-1">JPG, PNG, WebP · Max 5MB · Max 5 foto</p>
                </label>
                {formData.foto.length > 0 && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    {formData.foto.map((file, i) => (
                      <div key={i} className="relative h-20 w-20 rounded-lg overflow-hidden border">
                        <img src={URL.createObjectURL(file)} alt={`Foto ${i + 1}`} className="h-full w-full object-cover" />
                        <button type="button" onClick={() => removeFoto(i)} className="absolute top-1 right-1 rounded-full bg-destructive/90 text-destructive-foreground p-1 hover:bg-destructive">
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Submit */}
              <div className="flex gap-3">
                <button type="button" onClick={() => setStep("veicolo")} className="flex-1 h-11 rounded-lg border font-semibold text-sm transition hover:bg-accent">
                  Indietro
                </button>
                <button type="submit" disabled={submitting || !formData.testo.trim()} className="flex-1 h-11 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60 flex items-center justify-center gap-2">
                  {submitting ? <Loader2 className="h-5 w-5 animate-spin" /> : <> <Send className="h-5 w-5" /> Invia segnalazione </>}
                </button>
              </div>
            </form>
          </div>
        )}

        {step === "anteprima" && (
          <div className="max-w-2xl mx-auto">
            <div className="text-center mb-8">
              <h2 className="text-2xl font-semibold mb-2">Rivedi la segnalazione</h2>
              <p className="text-muted-foreground">Verifica i dati prima di inviare</p>
            </div>

            <div className="rounded-2xl border bg-card p-5 shadow-card space-y-4">
              <div>
                <p className="text-xs text-muted-foreground mb-1">Veicolo</p>
                <p className="font-semibold">{(() => { const s = veicoli.find((v) => v.id === veicoloSelezionato); return `${s?.targa ?? "-"} · ${(s?.sede_id != null && SEDE_LABELS[s.sede_id]) || (s?.sede_id != null ? `Sede ${s.sede_id}` : "-")}`; })()}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground mb-1">Categoria</p>
                <p className="flex items-center gap-2">
                  <CategoryIcon iconKey={getCategoriaConfig(formData.categoria).icon} className="h-5 w-5 text-primary" />
                  {getCategoriaConfig(formData.categoria).label}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground mb-1">Urgenza</p>
                <p className="flex items-center gap-2">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${getUrgenzaConfig(formData.urgenza).color}`}>
                    {getUrgenzaConfig(formData.urgenza).label.split(" - ")[0]}
                  </span>
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground mb-1">Descrizione</p>
                <p className="whitespace-pre-wrap">{formData.testo}</p>
              </div>
              {formData.foto.length > 0 && (
                <div>
                  <p className="text-xs text-muted-foreground mb-1">Foto ({formData.foto.length})</p>
                  <div className="flex gap-2 overflow-x-auto">
                    {formData.foto.map((file, i) => (
                      <img key={i} src={URL.createObjectURL(file)} alt={`Foto ${i + 1}`} className="h-20 w-20 rounded-lg object-cover" />
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="mt-6 flex gap-3">
              <button onClick={() => setStep("dettagli")} className="flex-1 h-11 rounded-lg border font-semibold text-sm transition hover:bg-accent">
                Modifica
              </button>
              <button onClick={handleSubmit} disabled={submitting} className="flex-1 h-11 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60 flex items-center justify-center gap-2">
                {submitting ? <Loader2 className="h-5 w-5 animate-spin" /> : <> <Send className="h-5 w-5" /> Conferma e invia </>}
              </button>
            </div>
          </div>
        )}

        {/* Storico segnalazioni */}
        {segnalazioniStorico.length > 0 && (
          <section className="mt-12">
            <h3 className="text-xl font-semibold mb-4 flex items-center gap-2"><History className="h-5 w-5" /> Le mie segnalazioni precedenti</h3>
            <div className="rounded-2xl border bg-card overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-muted/50 text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th className="pb-3 px-4">Veicolo</th>
                    <th className="pb-3 px-4">Categoria</th>
                    <th className="pb-3 px-4">Data</th>
                    <th className="pb-3 px-4">Stato</th>
                  </tr>
                </thead>
                <tbody>
                  {segnalazioniStorico.map((s) => (
                    <tr key={s.id} className="border-t">
                      <td className="py-3 px-4 font-semibold">#{s.veicolo_id}</td>
                      <td className="py-3 px-4">{s.categoria}</td>
                      <td className="py-3 px-4 text-muted-foreground">{new Date(s.creato_il).toLocaleDateString("it-IT")}</td>
                      <td className="py-3 px-4"><span className="rounded-full px-2 py-1 text-xs font-semibold bg-info/12 text-info">Inviata</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}