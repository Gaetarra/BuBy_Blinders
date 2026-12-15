import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { FotoVeicolo } from "@/components/FotoVeicolo";
import {
  MAPPA_MODELLI_BASE,
  PLACEHOLDER_FOTO_VEICOLO,
  costruisciMappaFotoModelli,
  fotoTipologiaFallback,
  risolviCandidatiFotoVeicolo,
  slugModelloVeicolo,
} from "@/lib/fotoVeicolo";

describe("fotoVeicolo helper", () => {
  it("mappa tutte le 56 varianti DAI in esattamente 48 modelli base", () => {
    expect(Object.keys(MAPPA_MODELLI_BASE)).toHaveLength(56);
    expect(new Set(Object.values(MAPPA_MODELLI_BASE)).size).toBe(48);

    // Le varianti motoristiche dello stesso modello condividono lo stesso file
    expect(slugModelloVeicolo("Dacia", "Duster 1.2 mHEV")).toBe("dacia-duster");
    expect(slugModelloVeicolo("Dacia", "Duster GPL")).toBe("dacia-duster");
    expect(slugModelloVeicolo("Dacia", "Duster 4x4")).toBe("dacia-duster");
    expect(slugModelloVeicolo("Peugeot", "208 Hybrid")).toBe("peugeot-208");
    expect(slugModelloVeicolo("Peugeot", "208 PureTech")).toBe("peugeot-208");
    expect(slugModelloVeicolo("Peugeot", "e-208")).toBe("peugeot-e-208");
    expect(slugModelloVeicolo("Citroën", "C3 PureTech")).toBe("citroen-c3");
    expect(slugModelloVeicolo("Fiat", "Doblò Cargo")).toBe("fiat-doblo-cargo");
    expect(slugModelloVeicolo("Fiat", "E-Doblò Cargo")).toBe(
      "fiat-e-doblo-cargo",
    );
    expect(slugModelloVeicolo("Bianchi", "E-Omnia C-Type")).toBe(
      "bianchi-e-omnia-c-type",
    );
  });

  it("applica priorità estensioni webp > png > jpg > jpeg", () => {
    const mappa = costruisciMappaFotoModelli({
      "../assets/foto-modelli/fiat-panda.jpg": "/assets/fiat-panda.jpg",
      "../assets/foto-modelli/fiat-panda.webp": "/assets/fiat-panda.webp",
      "../assets/foto-modelli/tesla-model-3.png": "/assets/tesla-model-3.png",
      "../assets/foto-modelli/tesla-model-3.jpeg": "/assets/tesla-model-3.jpeg",
    });

    expect(mappa["fiat-panda"]).toBe("/assets/fiat-panda.webp");
    expect(mappa["tesla-model-3"]).toBe("/assets/tesla-model-3.png");
  });

  it("risolve a cascata: override motorizzazione -> modello base -> tipologia -> placeholder", () => {
    const mappa = costruisciMappaFotoModelli({
      "../assets/foto-modelli/dacia-duster.webp": "/assets/dacia-duster.webp",
      "../assets/foto-modelli/dacia-duster-4x4.png":
        "/assets/dacia-duster-4x4.png",
    });

    const duster4x4 = risolviCandidatiFotoVeicolo(
      {
        marca: "Dacia",
        modello: "Duster 4x4",
        tipologia: "SUV 4x4",
        tipo: "auto",
        foto_tipologia_url: "/foto-tipologie/suv-4x4.webp",
      },
      mappa,
    );
    expect(duster4x4).toEqual([
      { src: "/assets/dacia-duster-4x4.png", isModello: true },
      { src: "/assets/dacia-duster.webp", isModello: true },
      { src: "/foto-tipologie/suv-4x4.webp", isModello: false },
      { src: PLACEHOLDER_FOTO_VEICOLO, isModello: false },
    ]);

    const dusterGpl = risolviCandidatiFotoVeicolo(
      {
        marca: "Dacia",
        modello: "Duster GPL",
        tipologia: "SUV",
        tipo: "auto",
      },
      mappa,
    );
    expect(dusterGpl).toEqual([
      { src: "/assets/dacia-duster.webp", isModello: true },
      { src: "/foto-tipologie/suv.webp", isModello: false },
      { src: PLACEHOLDER_FOTO_VEICOLO, isModello: false },
    ]);
  });

  it("deriva il fallback di tipologia anche senza foto_tipologia_url (es. Le mie prenotazioni)", () => {
    expect(
      fotoTipologiaFallback({
        marca: "Tesla",
        modello: "Model 3 RWD",
        tipologia: "Elettrica",
        tipo: "auto",
      }),
    ).toBe("/foto-tipologie/elettrica-premium.webp");
    expect(
      fotoTipologiaFallback({
        marca: "Fiat",
        modello: "500e",
        tipologia: "Elettrica",
        tipo: "auto",
      }),
    ).toBe("/foto-tipologie/elettrica-standard.webp");
    expect(
      fotoTipologiaFallback({
        marca: "Fiat",
        modello: "Ducato L2H2",
        tipologia: "Furgone",
        tipo: "furgone",
      }),
    ).toBe("/foto-tipologie/furgone-grande.webp");
    expect(
      fotoTipologiaFallback({
        marca: "Fiat",
        modello: "Scudo",
        tipologia: "Furgone",
        tipo: "furgone",
      }),
    ).toBe("/foto-tipologie/furgone-piccolo.webp");
    expect(
      fotoTipologiaFallback({
        tipologia: "E-bike city/trekking",
        tipo: "ebike",
      }),
    ).toBe("/foto-tipologie/e-bike-city-trekking.webp");
  });
  it("copre tutti i 48 modelli base con una foto locale nella cartella foto-modelli", () => {
    const slugBaseUnici = [...new Set(Object.values(MAPPA_MODELLI_BASE))];
    expect(slugBaseUnici).toHaveLength(48);

    for (const slugBase of slugBaseUnici) {
      const candidati = risolviCandidatiFotoVeicolo({
        marca: slugBase,
        modello: "",
      });
      expect(candidati[0]?.isModello, `Foto mancante per ${slugBase}`).toBe(
        true,
      );
    }
  });
});

describe("Componente FotoVeicolo", () => {
  it("mostra la foto modello locale con object-contain e scende su tipologia e placeholder in caso di errore", () => {
    render(
      <FotoVeicolo
        veicolo={{
          marca: "Fiat",
          modello: "Panda 1.0 Hybrid",
          tipologia: "Utilitaria",
          tipo: "auto",
          foto_tipologia_url: "/foto-tipologie/utilitaria.webp",
        }}
        alt="Fiat Panda 1.0 Hybrid"
      />,
    );

    const img = screen.getByRole("img", { name: "Fiat Panda 1.0 Hybrid" });
    expect(img.getAttribute("src")).toMatch(/fiat-panda\.webp/i);
    expect(img.className).toContain("object-contain");

    fireEvent.error(img);
    expect(img).toHaveAttribute("src", "/foto-tipologie/utilitaria.webp");
    expect(img.className).toContain("object-cover");

    fireEvent.error(img);
    expect(img).toHaveAttribute("src", PLACEHOLDER_FOTO_VEICOLO);
  });

  it("usa il fallback tipologia con object-cover per modelli senza foto dedicata e passa a placeholder.svg su errore", () => {
    render(
      <FotoVeicolo
        veicolo={{
          marca: "Buby",
          modello: "Prototipo Senza Foto",
          tipologia: "Utilitaria",
          tipo: "auto",
          foto_tipologia_url: "/foto-tipologie/utilitaria.webp",
        }}
        alt="Buby Prototipo Senza Foto"
      />,
    );

    const img = screen.getByRole("img", { name: "Buby Prototipo Senza Foto" });
    expect(img).toHaveAttribute("src", "/foto-tipologie/utilitaria.webp");
    expect(img.className).toContain("object-cover");

    fireEvent.error(img);
    expect(img).toHaveAttribute("src", PLACEHOLDER_FOTO_VEICOLO);
  });
});
