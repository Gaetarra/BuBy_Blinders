import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const ORA_RITIRO_DEFAULT = "09:00";
export const ORA_RICONSEGNA_DEFAULT = "18:00";

const ISO_PARZIALE_RE = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?$/;

function pad2(n: number): string {
  return String(n).padStart(2, "0");
}

export function dataLocaleOggi(adesso: Date = new Date()): string {
  return `${adesso.getFullYear()}-${pad2(adesso.getMonth() + 1)}-${pad2(adesso.getDate())}`;
}

export function adessoLocaleIso(adesso: Date = new Date()): string {
  return `${dataLocaleOggi(adesso)}T${pad2(adesso.getHours())}:${pad2(adesso.getMinutes())}:${pad2(adesso.getSeconds())}`;
}

export function estraiDataOra(
  valore: string | undefined,
  oraDefault: string,
): { data: string; ora: string } {
  if (!valore) return { data: "", ora: oraDefault };
  const match = ISO_PARZIALE_RE.exec(valore.trim());
  if (!match) return { data: "", ora: oraDefault };
  const [, anno, mese, giorno, ore, minuti] = match;
  return {
    data: `${anno}-${mese}-${giorno}`,
    ora: ore && minuti ? `${ore}:${minuti}` : oraDefault,
  };
}

export function componiIsoPeriodo(data: string, ora: string): string | undefined {
  if (!data) return undefined;
  const oraPulita = /^\d{2}:\d{2}$/.test(ora) ? ora : "00:00";
  return `${data}T${oraPulita}:00`;
}

export function normalizzaIsoPeriodo(
  valore: string | undefined,
  oraDefault: string,
): string | undefined {
  const { data, ora } = estraiDataOra(valore, oraDefault);
  return componiIsoPeriodo(data, ora);
}

export function validaPeriodoRicerca(
  daIso: string,
  aIso: string,
  adesso: Date = new Date(),
): string | null {
  if (!ISO_PARZIALE_RE.test(daIso) || !ISO_PARZIALE_RE.test(aIso)) {
    return "Seleziona date e orari validi per ritiro e riconsegna";
  }
  if (aIso <= daIso) {
    return "Data e ora di riconsegna devono essere successive al ritiro";
  }
  if (daIso < adessoLocaleIso(adesso)) {
    return "Data e ora di ritiro non possono essere nel passato";
  }
  return null;
}

function parseIsoComeUtcMs(iso: string): number {
  const match = ISO_PARZIALE_RE.exec(iso.trim());
  if (!match) return Number.NaN;
  const [, anno, mese, giorno, ore = "00", minuti = "00", secondi = "00"] = match;
  return Date.UTC(
    Number(anno),
    Number(mese) - 1,
    Number(giorno),
    Number(ore),
    Number(minuti),
    Number(secondi),
  );
}

/** Calcola i giorni a scatti di 24 ore arrotondati per eccesso, allineato all'API. */
export function calcolaGiorniNoleggio(daIso: string, aIso: string): number {
  const inizioMs = parseIsoComeUtcMs(daIso);
  const fineMs = parseIsoComeUtcMs(aIso);
  if (Number.isNaN(inizioMs) || Number.isNaN(fineMs) || fineMs <= inizioMs) {
    return 1;
  }
  return Math.max(1, Math.ceil((fineMs - inizioMs) / 86_400_000));
}

export function formattaDataOra(iso: string, stile: "lungo" | "breve" = "breve"): string {
  const match = ISO_PARZIALE_RE.exec(iso.trim());
  const data = match
    ? new Date(
        Number(match[1]),
        Number(match[2]) - 1,
        Number(match[3]),
        Number(match[4] ?? "0"),
        Number(match[5] ?? "0"),
        Number(match[6] ?? "0"),
      )
    : new Date(iso);
  if (stile === "lungo") {
    return data.toLocaleString("it-IT", {
      weekday: "long",
      day: "2-digit",
      month: "long",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }
  return data.toLocaleString("it-IT", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}
