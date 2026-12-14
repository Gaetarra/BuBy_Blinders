import { describe, expect, it } from "vitest";
import { nomeVeicolo } from "@/lib/veicoli";

describe("Nomi dei veicoli nell'area cliente", () => {
  it("mostra il modello e gestisce i cataloghi incompleti senza esporre la targa", () => {
    const completo = {
      tipo: "auto",
      marca: " Fiat ",
      modello: " Panda 1.0 Hybrid ",
      targa: "TEST001",
    };
    const incompleto = {
      tipo: "furgone",
      marca: null,
      modello: null,
      targa: "TEST002",
    };
    expect(nomeVeicolo(completo)).toBe("Fiat Panda 1.0 Hybrid");
    expect(nomeVeicolo(incompleto)).toBe("Furgone");
    expect(nomeVeicolo({ ...completo, marca: null })).toBe("Panda 1.0 Hybrid");
    expect(nomeVeicolo({ ...incompleto, tipo: "ebike" })).toBe("E-bike");
  });
});
