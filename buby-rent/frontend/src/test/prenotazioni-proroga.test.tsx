import {
  Outlet,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Route as PrenotazioniRoute } from "@/routes/clienti/prenotazioni";
import { clearSession, saveSession } from "@/lib/session";
import * as api from "@/lib/api";

const TEST_JWT = `eyJhbGciOiJIUzI1NiJ9.${btoa(JSON.stringify({ exp: 4_000_000_000 }))}.sig`;

function renderPrenotazioni() {
  const component = PrenotazioniRoute.options.component;
  if (!component) throw new Error("component di rotta non definito");
  const rootTestRoute = createRootRoute({ component: () => <Outlet /> });
  const testRoute = createRoute({
    getParentRoute: () => rootTestRoute,
    path: "/clienti/prenotazioni",
    validateSearch: PrenotazioniRoute.options.validateSearch,
    component,
  });
  const router = createRouter({
    routeTree: rootTestRoute.addChildren([testRoute]),
    history: createMemoryHistory({ initialEntries: ["/clienti/prenotazioni"] }),
  });
  return render(<RouterProvider router={router} />);
}

describe("Area clienti: proroga prenotazione", () => {
  beforeEach(() => {
    saveSession({
      token: TEST_JWT,
      user: {
        id: 10,
        email: "cliente@example.test",
        ruolo: "cliente",
        cliente_id: 1,
        sede_id: null,
      },
    });
  });

  afterEach(() => {
    clearSession();
    vi.restoreAllMocks();
  });

  it("permette al cliente di prorogare una prenotazione confermata o in corso", async () => {
    vi.spyOn(api, "getMyPrenotazioni").mockResolvedValue([
      {
        id: 42,
        veicolo_id: 1,
        cliente_id: 1,
        inizio: "2027-02-10T09:00:00",
        fine: "2027-02-12T18:00:00",
        stato: "in_corso",
        veicolo: {
          id: 1,
          sede_id: 1,
          tipo: "auto",
          targa: "TO001AA",
          stato: "noleggiato",
          km: 15000,
        },
      },
    ]);
    const prorogaSpy = vi.spyOn(api, "prorogaPrenotazione").mockResolvedValue({
      id: 42,
      veicolo_id: 1,
      cliente_id: 1,
      inizio: "2027-02-10T09:00:00",
      fine: "2027-02-14T18:00:00",
      stato: "in_corso",
      veicolo: {
        id: 1,
        sede_id: 1,
        tipo: "auto",
        targa: "TO001AA",
        stato: "noleggiato",
        km: 15000,
      },
    });

    renderPrenotazioni();

    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Proroga" }),
      ).toBeInTheDocument(),
    );
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Proroga" }));
    });

    const input = screen.getByLabelText("Nuova riconsegna prenotazione 42");
    await act(async () => {
      fireEvent.change(input, { target: { value: "2027-02-14T18:00" } });
    });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Conferma proroga" }));
    });

    await waitFor(() =>
      expect(prorogaSpy).toHaveBeenCalledWith(TEST_JWT, 42, "2027-02-14T18:00"),
    );
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(
        /BR-000042 prorogata/,
      ),
    );
  });
});
