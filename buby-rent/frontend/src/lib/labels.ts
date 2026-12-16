import type { LucideIcon } from "lucide-react";

export const STATO_VEICOLO: Record<string, { label: string; tone: string }> = {
  disponibile: { label: "Disponibile", tone: "bg-success/12 text-success" },
  prenotato: { label: "Prenotato", tone: "bg-info/12 text-info" },
  noleggiato: { label: "Noleggiato", tone: "bg-primary/12 text-primary" },
  in_manutenzione: { label: "In manutenzione", tone: "bg-warning/15 text-accent-foreground" },
  danneggiato: { label: "Danneggiato", tone: "bg-destructive/12 text-destructive" },
  in_trasferimento: { label: "In trasferimento", tone: "bg-secondary/12 text-secondary" },
};
export const STATO_PREN: Record<string, string> = {
  richiesta: "Richiesta", confermata: "Confermata", in_corso: "In corso", conclusa: "Conclusa", annullata: "Annullata",
};
export const STATO_MANUTENZIONE: Record<string, { label: string; tone: string }> = {
  programmata: { label: "Programmata", tone: "bg-info/12 text-info" },
  in_corso: { label: "In corso", tone: "bg-warning/15 text-accent-foreground" },
  completata: { label: "Completata", tone: "bg-success/12 text-success" },
  annullata: { label: "Annullata", tone: "bg-muted text-muted-foreground" },
};
export const STATO_TRASFERIMENTO: Record<string, { label: string; tone: string }> = {
  programmato: { label: "Programmato", tone: "bg-info/12 text-info" },
  in_corso: { label: "In corso", tone: "bg-secondary/12 text-secondary" },
  completato: { label: "Completato", tone: "bg-success/12 text-success" },
  annullato: { label: "Annullato", tone: "bg-muted text-muted-foreground" },
};
export const TIPO: Record<string, string> = { auto: "Auto", furgone: "Furgone", ebike: "E-bike", moto: "Moto" };
export const RUOLO: Record<string, string> = { cliente: "Cliente", operatore: "Operatore", ceo: "Direzione", admin: "Amministratore" };

/** Nomi delle 5 sedi allineate ai dati DAI. */
export const SEDE_LABELS: Record<number, string> = {
  1: "Torino Lingotto",
  2: "Alba",
  3: "Bardonecchia",
  4: "Stresa",
  5: "Casale Monferrato",
};

export const TIPI_VEICOLO = ["auto", "furgone", "ebike"] as const;

export const sedeLabel = (id: number | null | undefined, fallback: Record<number, string> = SEDE_LABELS): string =>
  id == null ? "Tutte le sedi" : fallback[id] ?? `Sede ${id}`;

export function tipoIconSafe(icons: Record<string, LucideIcon>, tipo: string | undefined, fallback: LucideIcon): LucideIcon {
  return (tipo && icons[tipo]) || fallback;
}

export function nomeVeicolo(v?: { marca?: string | null; modello?: string | null } | null): string {
  return [v?.marca, v?.modello].filter(Boolean).join(" ");
}

export function specificheVeicolo(v?: { alimentazione?: string | null; posti?: number | null } | null): string {
  return [v?.alimentazione, v?.posti != null ? `${v.posti} ${v.posti === 1 ? "posto" : "posti"}` : null]
    .filter(Boolean)
    .join(" · ");
}