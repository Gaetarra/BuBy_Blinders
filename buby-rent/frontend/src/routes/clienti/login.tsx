import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, Eye, EyeOff, Loader2, Lock, Mail, ShieldCheck, UserPlus } from "lucide-react";
import { loginApi, registerApi, API_URL } from "@/lib/api";
import { readSession, saveSession } from "@/lib/session";

export const Route = createFileRoute("/clienti/login")({
  head: () => ({
    meta: [
      { title: "Accesso clienti · Buby Rent" },
      { name: "description", content: "Accedi alla tua area clienti Buby Rent per prenotare veicoli e segnalare problemi." },
      { property: "og:title", content: "Accesso clienti · Buby Rent" },
      { property: "og:description", content: "Area clienti Buby Rent per prenotazioni e segnalazioni." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: ClientLoginPage,
});

function ClientLoginPage() {
  const navigate = useNavigate({ from: "/clienti/login" });
  const [isRegister, setIsRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [nome, setNome] = useState("");
  const [tipo, setTipo] = useState<"privato" | "azienda">("privato");
  const [show, setShow] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (readSession()) navigate({ to: "/clienti/veicoli", search: { sede_id: undefined, da: undefined, a: undefined, tipo: undefined } });
  }, [navigate]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      let token: string;
      if (isRegister) {
        const user = await registerApi(nome.trim(), email.trim(), password, tipo);
        token = await loginApi(email.trim(), password);
      } else {
        token = await loginApi(email.trim(), password);
      }
      const user = await getMe(token);
      if (user.ruolo !== "cliente") {
        throw new Error("Accesso riservato ai clienti");
      }
      saveSession({ token, user });
      navigate({ to: "/clienti/veicoli", search: { sede_id: undefined, da: undefined, a: undefined, tipo: undefined } });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Accesso non riuscito");
    } finally {
      setLoading(false);
    }
  }

  async function getMe(token: string) {
    const res = await fetch(`${API_URL}/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) throw new Error("Impossibile verificare l'utente");
    return res.json();
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-gradient-deep text-brand-deep-foreground lg:flex lg:flex-col lg:justify-between lg:p-12">
        <div className="grid-pattern absolute inset-0" aria-hidden />
        <div className="relative flex items-center gap-3">
          <Logo />
          <span className="font-display text-xl font-semibold">Buby Rent</span>
        </div>
        <div className="relative max-w-lg">
          <p className="mb-4 text-xs font-semibold uppercase tracking-[0.2em] text-primary">Area clienti</p>
          <h1 className="text-5xl font-semibold leading-[1.05]">
            {isRegister ? "Crea il tuo account" : "Benvenuto, prenota il tuo veicolo"}
          </h1>
          <p className="mt-6 text-lg opacity-75">
            {isRegister
              ? "Registrati per accedere a tariffe vantaggiose, storico prenotazioni e segnalazioni."
              : "Auto, furgoni ed e-bike: cerca per categoria, confronta i prezzi e prenota in pochi click."}
          </p>
        </div>
        <div className="relative grid grid-cols-3 gap-6 border-t border-brand-deep-foreground/15 pt-8">
          {[["5", "Sedi in Italia"], ["3", "Tipi di veicolo"], ["24/7", "Assistenza"]].map(([n, l]) => (
            <div key={l}>
              <div className="font-display text-3xl font-semibold">{n}</div>
              <div className="text-sm opacity-60">{l}</div>
            </div>
          ))}
        </div>
      </aside>

      <main className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-10 flex items-center gap-3 lg:hidden">
            <Logo />
            <span className="font-display text-xl font-semibold">Buby Rent</span>
          </div>
          <div className="mb-6 flex gap-2">
            <button
              onClick={() => { setIsRegister(false); setError(null); }}
              className={`flex-1 h-10 rounded-lg font-semibold transition ${
                !isRegister
                  ? "bg-gradient-brand text-primary-foreground shadow-glow"
                  : "bg-transparent text-muted-foreground hover:bg-accent"
              }`}
            >
              Accedi
            </button>
            <button
              onClick={() => { setIsRegister(true); setError(null); }}
              className={`flex-1 h-10 rounded-lg font-semibold transition ${
                isRegister
                  ? "bg-gradient-brand text-primary-foreground shadow-glow"
                  : "bg-transparent text-muted-foreground hover:bg-accent"
              }`}
            >
              Registrati
            </button>
          </div>

          <h2 className="text-3xl font-semibold">{isRegister ? "Crea account" : "Accedi"}</h2>
          <p className="mt-2 text-sm text-muted-foreground">
            {isRegister
              ? "Compila i campi per registrarti come cliente."
              : "Usa le tue credenziali per accedere all'area clienti."}
          </p>

          <form onSubmit={onSubmit} className="mt-8 space-y-5">
            {isRegister && (
              <Field label="Nome completo" icon={<UserPlus className="h-4 w-4" />}>
                <input type="text" required autoComplete="name" value={nome} onChange={(e) => setNome(e.target.value)}
                  placeholder="Mario Rossi" className="h-full w-full bg-transparent outline-none placeholder:text-muted-foreground/60" />
              </Field>
            )}
            {isRegister && (
              <Field label="Tipo cliente" icon={<ShieldCheck className="h-4 w-4" />}>
                <select value={tipo} onChange={(e) => setTipo(e.target.value as "privato" | "azienda")}
                  className="h-full w-full bg-transparent outline-none appearance-none">
                  <option value="privato">Privato</option>
                  <option value="azienda">Azienda</option>
                </select>
              </Field>
            )}

            <Field label="Email" icon={<Mail className="h-4 w-4" />}>
              <input type="email" required autoComplete={isRegister ? "email" : "username"} value={email} onChange={(e) => setEmail(e.target.value)}
                placeholder="mario@email.it" className="h-full w-full bg-transparent outline-none placeholder:text-muted-foreground/60" />
            </Field>
            <Field label="Password" icon={<Lock className="h-4 w-4" />}>
              <input type={show ? "text" : "password"} required autoComplete={isRegister ? "new-password" : "current-password"} value={password}
                onChange={(e) => setPassword(e.target.value)} placeholder="••••••••"
                className="h-full w-full bg-transparent outline-none placeholder:text-muted-foreground/60" />
              <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? "Nascondi password" : "Mostra password"}
                className="text-muted-foreground hover:text-foreground">
                {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </Field>

            {error && <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/8 px-3 py-2.5 text-sm text-destructive">{error}</div>}

            {isRegister && (
              <label className="flex items-start gap-2 text-sm text-muted-foreground">
                <input type="checkbox" required className="mt-1 h-4 w-4 rounded border-input bg-background text-primary focus:ring-primary" />
                <span>Accetto l'<a href="/privacy" className="underline hover:text-primary">informativa privacy</a> e autorizzo il trattamento dei dati (GDPR)</span>
              </label>
            )}

            <button type="submit" disabled={loading}
              className="flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-gradient-brand font-semibold text-primary-foreground shadow-glow transition hover:brightness-110 disabled:opacity-60">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <> {isRegister ? "Registrati" : "Accedi"} <ArrowRight className="h-4 w-4" /></>}
            </button>
          </form>

          <div className="my-6 flex items-center gap-3 text-xs text-muted-foreground">
            <span className="h-px flex-1 bg-border" /> oppure <span className="h-px flex-1 bg-border" />
          </div>

          <button onClick={() => { setIsRegister(!isRegister); setError(null); }}
            className="h-11 w-full rounded-lg border border-secondary/30 font-semibold text-secondary transition hover:bg-secondary hover:text-secondary-foreground">
            {isRegister ? "Hai già un account? Accedi" : "Non hai un account? Registrati"}
          </button>

          <p className="mt-10 flex items-start gap-2 text-xs text-muted-foreground">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
            Accesso protetto con token JWT. Server: {API_URL}
          </p>
        </div>
      </main>
    </div>
  );
}

function Field({ label, icon, children }: { label: string; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium">{label}</span>
      <span className="flex h-11 items-center gap-2.5 rounded-lg border border-input bg-card px-3 text-sm transition focus-within:border-primary focus-within:ring-4 focus-within:ring-ring/15">
        <span className="text-muted-foreground">{icon}</span>
        {children}
      </span>
    </label>
  );
}

export function Logo() {
  return (
    <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-brand font-display text-lg font-bold text-primary-foreground shadow-glow">B</span>
  );
}