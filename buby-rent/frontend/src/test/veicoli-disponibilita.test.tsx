import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  Outlet,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Route as VeicoliRoute } from "@/routes/clienti/veicoli";
import { clearSession, saveSession } from "@/lib/session";
import {
  ORA_RICONSEGNA_DEFAULT,
  ORA_RITIRO_DEFAULT,
  calcolaGiorniNoleggio,
  componiIsoPeriodo,
  estraiDataOra,
  normalizzaIsoPeriodo,
  validaPeriodoRicerca,
} from "@/lib/utils";
import * as api from "@/lib/api";

describe("Helper periodo e calcolo giorni", () => {
  it("estrae e normalizza date con orari di default 09:00 e 18:00", () => {
    expect(estraiDataOra(undefined, ORA_RITIRO_DEFAULT)).toEqual({ data: "", ora: "09:00" });
    expect(estraiDataOra("2026-12-20", ORA_RITIRO_DEFAULT)).toEqual({ data: "2026-12-20", ora: "09:00" });
    expect(estraiDataOra("2026-12-20T14:30:00", ORA_RICONSEGNA_DEFAULT)).toEqual({ data: "2026-12-20", ora: "14:30" });
    expect(normalizzaIsoPeriodo("2026-12-20", ORA_RICONSEGNA_DEFAULT)).toBe("2026-12-20T18:00:00");
    expect(componiIsoPeriodo("2026-12-20", "10:15")).toBe("2026-12-20T10:15:00");
  });

  it("calcola i giorni a scatti di 24 ore arrotondati per eccesso anche attraverso il cambio ora", () => {
    expect(calcolaGiorniNoleggio("2026-12-20T09:00:00", "2026-12-20T18:00:00")).toBe(1);
    expect(calcolaGiorniNoleggio("2026-12-20T09:00:00", "2026-12-21T09:00:00")).toBe(1);
    expect(calcolaGiorniNoleggio("2026-12-20T09:00:00", "2026-12-21T18:00:00")).toBe(2);
    // Transizione ora solare autunnale (25h locali, 24h nominali -> 1 giorno)
    expect(calcolaGiorniNoleggio("2026-10-24T09:00:00", "2026-10-25T09:00:00")).toBe(1);
  });

  it("valida noleggi in giornata e blocca periodi invertiti o nel passato", () => {
    const adesso = new Date(2026, 11, 20, 8, 30, 0);
    expect(validaPeriodoRicerca("2026-12-20T09:00:00", "2026-12-20T18:00:00", adesso)).toBeNull();
    expect(validaPeriodoRicerca("2026-12-20T18:00:00", "2026-12-20T09:00:00", adesso)).toMatch(/successive al ritiro/i);
    expect(validaPeriodoRicerca("2026-12-20T08:00:00", "2026-12-20T18:00:00", adesso)).toMatch(/passato/i);
  });
});

const TEST_JWT = `eyJhbGciOiJIUzI1NiJ9.${btoa(JSON.stringify({ exp: 4_000_000_000 }))}.sig`;

describe("Ricerca veicoli area clienti", () => {
  beforeEach(() => {
    saveSession({
      token: TEST_JWT,
      user: { id: 1, email: "cliente@example.test", ruolo: "cliente", cliente_id: 1, sede_id: null },
    });
  });

  afterEach(() => {
    clearSession();
    vi.restoreAllMocks();
  });

  it("esegue la ricerca reattiva con orari, aggiorna al cambio data e mostra il badge Disponibile", async () => {
    const getVeicoliSpy = vi
      .spyOn(api, "getVeicoliDisponibili")
      .mockResolvedValueOnce([
        {
          id: 1,
          sede_id: 1,
          tipo: "auto",
          targa: "TO001AA",
          marca: "Fiat",
          modello: "Panda",
          stato: "noleggiato",
          km: 12000,
          prezzo_giornaliero: 35,
          prezzo_settimanale: 210,
        },
      ])
      .mockResolvedValueOnce([]);
    vi.spyOn(api, "getPrevisioneMigliorPrezzo").mockResolvedValue(null);

    const VeicoliComponent = VeicoliRoute.options.component;
    if (!VeicoliComponent) throw new Error("VeicoliRoute component non definito");

    const rootTestRoute = createRootRoute({ component: () => <Outlet /> });
    const veicoliTestRoute = createRoute({
      getParentRoute: () => rootTestRoute,
      path: "/clienti/veicoli",
      ...(VeicoliRoute.options.validateSearch
        ? { validateSearch: VeicoliRoute.options.validateSearch }
        : {}),
      component: VeicoliComponent,
    });
    const testRouteTree = rootTestRoute.addChildren([veicoliTestRoute]);

    const router = createRouter({
      routeTree: testRouteTree,
      history: createMemoryHistory({
        initialEntries: [
          "/clienti/veicoli?sede_id=1&da=2027-01-10T09:00:00&a=2027-01-10T18:00:00",
        ],
      }),
    });

    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Fiat Panda")).toBeInTheDocument();
    });

    expect(getVeicoliSpy).toHaveBeenCalledWith(
      TEST_JWT,
      { sede_id: 1, da: "2027-01-10T09:00:00", a: "2027-01-10T18:00:00" },
      expect.any(AbortSignal),
    );
    expect(screen.getByText("Disponibile")).toBeInTheDocument();
    expect(screen.queryByText("Noleggiato")).not.toBeInTheDocument();

    // Cambiando la data di riconsegna si rilancia la ricerca e sparisce il risultato precedente
    const inputRiconsegna = screen.getByLabelText("Riconsegna *");
    await act(async () => {
      fireEvent.change(inputRiconsegna, { target: { value: "2027-01-11" } });
    });

    await waitFor(() => {
      expect(screen.getByText("Nessun veicolo disponibile")).toBeInTheDocument();
    });
    expect(screen.queryByText("Fiat Panda")).not.toBeInTheDocument();
    expect(getVeicoliSpy).toHaveBeenLastCalledWith(
      TEST_JWT,
      { sede_id: 1, da: "2027-01-10T09:00:00", a: "2027-01-11T18:00:00" },
      expect.any(AbortSignal),
    );
  });
});
