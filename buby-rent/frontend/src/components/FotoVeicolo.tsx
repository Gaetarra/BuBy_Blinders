import { useEffect, useMemo, useState } from "react";
import {
  PLACEHOLDER_FOTO_VEICOLO,
  risolviCandidatiFotoVeicolo,
  type VeicoloFotoInput,
} from "@/lib/fotoVeicolo";

export interface FotoVeicoloProps {
  veicolo?: VeicoloFotoInput | null | undefined;
  alt: string;
  className?: string | undefined;
  hoverZoom?: boolean | undefined;
}

/**
 * Mostra la foto del veicolo seguendo la cascata:
 * foto modello (`src/assets/foto-modelli/`) -> foto tipologia (`/foto-tipologie/`) -> placeholder Buby Rent.
 * Le foto modello usano `object-contain` su sfondo chiaro neutro; i placeholder usano `object-cover`.
 */
export function FotoVeicolo({
  veicolo,
  alt,
  className = "mb-3 aspect-[16/10] w-full",
  hoverZoom = true,
}: FotoVeicoloProps) {
  const haVeicolo = Boolean(veicolo);
  const marca = veicolo?.marca;
  const modello = veicolo?.modello;
  const tipologia = veicolo?.tipologia;
  const tipo = veicolo?.tipo;
  const fotoTipologiaUrl = veicolo?.foto_tipologia_url;

  const candidati = useMemo(
    () =>
      risolviCandidatiFotoVeicolo(
        haVeicolo
          ? {
              marca,
              modello,
              tipologia,
              tipo,
              foto_tipologia_url: fotoTipologiaUrl,
            }
          : null,
      ),
    [haVeicolo, marca, modello, tipologia, tipo, fotoTipologiaUrl],
  );

  const firmaCandidati = candidati.map((c) => c.src).join("|");
  const [indice, setIndice] = useState(0);

  useEffect(() => {
    setIndice(0);
  }, [firmaCandidati]);

  const corrente = candidati[indice] ?? {
    src: PLACEHOLDER_FOTO_VEICOLO,
    isModello: false,
  };

  const containerBg = corrente.isModello
    ? "bg-white/95 dark:bg-muted/40 border border-border/50"
    : "bg-muted";

  const imgFit = corrente.isModello ? "object-contain p-2" : "object-cover";
  const zoomClass = hoverZoom ? "transition duration-300 hover:scale-105" : "";

  return (
    <div
      className={`relative overflow-hidden rounded-xl ${containerBg} ${className}`}
    >
      <img
        src={corrente.src}
        alt={alt}
        loading="lazy"
        onError={() => {
          setIndice((attuale) =>
            attuale + 1 < candidati.length ? attuale + 1 : attuale,
          );
        }}
        className={`h-full w-full ${imgFit} ${zoomClass}`}
      />
    </div>
  );
}
