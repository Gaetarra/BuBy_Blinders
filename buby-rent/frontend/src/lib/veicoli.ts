import type { Veicolo } from "./api";
import { TIPO } from "./labels";

/** Titolo per il cliente: marca e modello, senza identificativi tecnici. */
export function nomeVeicolo(
  veicolo: Pick<Veicolo, "tipo" | "marca" | "modello"> | null | undefined,
): string {
  if (!veicolo) return "Veicolo";
  const nome = [veicolo.marca?.trim(), veicolo.modello?.trim()]
    .filter(Boolean)
    .join(" ");
  return nome || TIPO[veicolo.tipo] || "Veicolo";
}
