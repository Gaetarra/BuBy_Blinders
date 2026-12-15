/**
 * Risoluzione delle immagini veicolo a cascata lato frontend:
 * 1. Foto specifica del modello in `src/assets/foto-modelli/` (.webp/.png/.jpg/.jpeg)
 * 2. Foto della tipologia (da API `foto_tipologia_url` o derivata da `tipologia`/`tipo`)
 * 3. Placeholder generico Buby Rent (`/foto-tipologie/placeholder.svg`)
 */

export const PLACEHOLDER_FOTO_VEICOLO = "/foto-tipologie/placeholder.svg";

export interface VeicoloFotoInput {
  marca?: string | null | undefined;
  modello?: string | null | undefined;
  tipologia?: string | null | undefined;
  tipo?: string | null | undefined;
  targa?: string | null | undefined;
  foto_tipologia_url?: string | null | undefined;
}

export interface CandidatoFotoVeicolo {
  src: string;
  isModello: boolean;
}

/**
 * Mappa gli slug completi `(marca + modello)` dei 56 veicoli DAI verso i
 * 48 slug canonici dei modelli base (raggruppando le varianti di motorizzazione).
 */
export const MAPPA_MODELLI_BASE: Readonly<Record<string, string>> = {
  "bmw-i4-edrive40": "bmw-i4",
  "citroen-c3-puretech": "citroen-c3",
  "dacia-duster-1-2-mhev": "dacia-duster",
  "dacia-duster-4x4": "dacia-duster",
  "dacia-duster-gpl": "dacia-duster",
  "dacia-jogger-1-0-gpl": "dacia-jogger",
  "dacia-jogger-hybrid-140": "dacia-jogger",
  "dacia-sandero-stepway-gpl": "dacia-sandero-stepway",
  "fiat-500c-hybrid": "fiat-500c",
  "fiat-500e": "fiat-500e",
  "fiat-panda-1-0-hybrid": "fiat-panda",
  "fiat-tipo-sw": "fiat-tipo-sw",
  "jeep-avenger-1-2": "jeep-avenger",
  "jeep-avenger-1-2-e-hybrid": "jeep-avenger",
  "jeep-compass-4xe": "jeep-compass",
  "jeep-renegade-1-5-mhev": "jeep-renegade",
  "lancia-ypsilon-1-2-hybrid": "lancia-ypsilon",
  "mg-mg4-electric": "mg-mg4",
  "mini-cooper-cabrio": "mini-cooper-cabrio",
  "nissan-qashqai-1-3-mhev": "nissan-qashqai",
  "peugeot-2008-hybrid": "peugeot-2008",
  "peugeot-2008-puretech": "peugeot-2008",
  "peugeot-208-hybrid": "peugeot-208",
  "peugeot-208-puretech": "peugeot-208",
  "peugeot-e-208": "peugeot-e-208",
  "renault-5-e-tech": "renault-5-e-tech",
  "renault-captur-hybrid": "renault-captur",
  "renault-clio-tce": "renault-clio",
  "renault-clio-tce-gpl": "renault-clio",
  "skoda-kodiaq-2-0-tdi-4x4": "skoda-kodiaq",
  "skoda-octavia-wagon-2-0-tdi": "skoda-octavia-wagon",
  "suzuki-ignis-4x4": "suzuki-ignis-4x4",
  "suzuki-swift-4x4-hybrid": "suzuki-swift-4x4",
  "tesla-model-3-rwd": "tesla-model-3",
  "toyota-aygo-x-1-0": "toyota-aygo-x",
  "toyota-corolla-touring-sports-hybrid": "toyota-corolla-touring-sports",
  "toyota-rav4-hybrid-awd": "toyota-rav4",
  "toyota-yaris-cross-hybrid": "toyota-yaris-cross",
  "toyota-yaris-hybrid": "toyota-yaris",
  "volkswagen-golf-1-5-etsi": "volkswagen-golf",
  "volkswagen-golf-1-5-tsi": "volkswagen-golf",
  "volkswagen-passat-variant-2-0-tdi": "volkswagen-passat-variant",
  "volkswagen-polo-1-0-tsi": "volkswagen-polo",
  "citroen-berlingo-van": "citroen-berlingo-van",
  "fiat-doblo-cargo": "fiat-doblo-cargo",
  "fiat-ducato-l2h2": "fiat-ducato",
  "fiat-e-doblo-cargo": "fiat-e-doblo-cargo",
  "fiat-scudo": "fiat-scudo",
  "ford-transit-custom-l2": "ford-transit-custom",
  "iveco-daily-35s14": "iveco-daily",
  "peugeot-e-expert": "peugeot-e-expert",
  "renault-master-l3h2": "renault-master",
  "bianchi-e-omnia-c-type": "bianchi-e-omnia-c-type",
  "cube-kathmandu-hybrid": "cube-kathmandu-hybrid",
  "cube-reaction-hybrid": "cube-reaction-hybrid",
  "thok-e-k2": "thok-e-k2",
};

const SLUG_TIPOLOGIE_NOTI = new Set([
  "utilitaria",
  "utilitaria-cabrio",
  "compatta",
  "compatta-4x4",
  "station-wagon",
  "suv",
  "suv-4x4",
  "monovolume-7-posti",
  "elettrica-standard",
  "elettrica-premium",
  "furgone-piccolo",
  "furgone-grande",
  "furgone-elettrico",
  "e-bike-city-trekking",
  "e-bike-mtb",
]);

const PRIORITA_ESTENSIONI: Readonly<Record<string, number>> = {
  webp: 4,
  png: 3,
  jpg: 2,
  jpeg: 1,
};

const FOTO_MODELLI_RAW = import.meta.glob<string>(
  "../assets/foto-modelli/*.{webp,png,jpg,jpeg,WEBP,PNG,JPG,JPEG}",
  { eager: true, import: "default" },
);

/** Normalizza una stringa in slug kebab-case ASCII senza accenti. */
export function slugifica(valore: string): string {
  return valore
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

/**
 * Converte il dizionario `import.meta.glob` in una mappa `slug -> url`
 * scegliendo in modo deterministico l'estensione preferita (`webp > png > jpg > jpeg`).
 */
export function costruisciMappaFotoModelli(
  entries: Readonly<Record<string, string>>,
): Record<string, string> {
  const migliori: Record<string, { url: string; priorita: number }> = {};

  for (const [percorso, url] of Object.entries(entries)) {
    const nomeFile = percorso.split("/").pop();
    if (!nomeFile) continue;
    const ultimoPunto = nomeFile.lastIndexOf(".");
    if (ultimoPunto <= 0) continue;

    const stem = slugifica(nomeFile.slice(0, ultimoPunto));
    const ext = nomeFile.slice(ultimoPunto + 1).toLowerCase();
    if (!stem) continue;

    const priorita = PRIORITA_ESTENSIONI[ext] ?? 0;
    const esistente = migliori[stem];
    if (!esistente || priorita > esistente.priorita) {
      migliori[stem] = { url, priorita };
    }
  }

  const mappa: Record<string, string> = {};
  for (const [slug, info] of Object.entries(migliori)) {
    mappa[slug] = info.url;
  }
  return mappa;
}

const FOTO_MODELLI_MAPPA = costruisciMappaFotoModelli(FOTO_MODELLI_RAW);

/** Restituisce gli slug candidati per un modello (prima specifico, poi modello base). */
export function slugModelloVeicolo(
  marca?: string | null,
  modello?: string | null,
): string | null {
  const testo = [marca, modello].filter((p) => Boolean(p?.trim())).join(" ");
  const slugCompleto = slugifica(testo);
  if (!slugCompleto) return null;
  return MAPPA_MODELLI_BASE[slugCompleto] ?? slugCompleto;
}

/** Deriva l'URL `/foto-tipologie/<slug>.webp` quando non fornito esplicitamente dall'API. */
export function fotoTipologiaFallback(
  veicolo?: VeicoloFotoInput | null,
): string | null {
  if (!veicolo) return null;

  const esplicita = veicolo.foto_tipologia_url?.trim();
  if (esplicita) return esplicita;

  if (veicolo.tipologia) {
    const slugTipologia = slugifica(veicolo.tipologia);
    if (SLUG_TIPOLOGIE_NOTI.has(slugTipologia)) {
      return `/foto-tipologie/${slugTipologia}.webp`;
    }
    if (slugTipologia === "elettrica") {
      const marcaSlug = slugifica(veicolo.marca ?? "");
      const premium = marcaSlug === "bmw" || marcaSlug === "tesla";
      return `/foto-tipologie/${premium ? "elettrica-premium" : "elettrica-standard"}.webp`;
    }
    if (slugTipologia === "furgone") {
      const modelloSlug = slugifica(veicolo.modello ?? "");
      const grande = /(ducato|transit|daily|master)/.test(modelloSlug);
      return `/foto-tipologie/${grande ? "furgone-grande" : "furgone-piccolo"}.webp`;
    }
  }

  if (veicolo.tipo === "auto") return "/foto-tipologie/utilitaria.webp";
  if (veicolo.tipo === "furgone") return "/foto-tipologie/furgone-piccolo.webp";
  if (veicolo.tipo === "ebike")
    return "/foto-tipologie/e-bike-city-trekking.webp";

  return null;
}

/**
 * Restituisce l'elenco ordinato dei candidati immagine per un veicolo:
 * foto modello (se presente nella cartella) -> foto tipologia -> placeholder Buby Rent.
 */
export function risolviCandidatiFotoVeicolo(
  veicolo?: VeicoloFotoInput | null,
  mappaModelli: Readonly<Record<string, string>> = FOTO_MODELLI_MAPPA,
): CandidatoFotoVeicolo[] {
  const candidati: CandidatoFotoVeicolo[] = [];
  const visti = new Set<string>();

  const aggiungi = (src: string | null | undefined, isModello: boolean) => {
    if (!src || visti.has(src)) return;
    visti.add(src);
    candidati.push({ src, isModello });
  };

  if (veicolo) {
    const testoModello = [veicolo.marca, veicolo.modello]
      .filter((p) => Boolean(p?.trim()))
      .join(" ");
    const slugCompleto = slugifica(testoModello);
    if (slugCompleto) {
      const urlEsatto = mappaModelli[slugCompleto];
      if (urlEsatto) {
        aggiungi(urlEsatto, true);
      }
      const slugBase = MAPPA_MODELLI_BASE[slugCompleto];
      if (slugBase) {
        const urlBase = mappaModelli[slugBase];
        if (urlBase) {
          aggiungi(urlBase, true);
        }
      }
    }
  }

  aggiungi(fotoTipologiaFallback(veicolo), false);
  aggiungi(PLACEHOLDER_FOTO_VEICOLO, false);
  return candidati;
}
