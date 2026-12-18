import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  Outlet,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Route as DashboardRoute } from "@/routes/dashboard";
import { clearSession, saveSession } from "@/lib/session";
import * as api from "@/lib/api";

const TEST_JWT = `eyJhbGciOiJIUzI1NiJ9.${btoa(JSON.stringify({ exp: 4_000_000_000 }))}.sig`;

function renderDashboard() {
  const component = DashboardRoute.options.component;
  if (!component) throw new Error("component di rotta non definito");
  const rootTestRoute = createRootRoute({ component: () => <Outlet /> });
  const testRoute = createRoute({
    getParentRoute: () => rootTestRoute,
    path: "/dashboard",
    component,
  });
  const router = createRouter({
    routeTree: rootTestRoute.addChildren([testRoute]),
    history: createMemoryHistory({ initialEntries: ["/dashboard"] }),
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("Operatività sede: check-in/check-out operatore", () => {
  beforeEach(() => {
    saveSession({
      token: TEST_JWT,
      user: { id: 2, email: "operatore@example.test", ruolo: "operatore", cliente_id: null, sede_id: 1 },
    });
    vi.spyOn(api, "getSedi").mockResolvedValue([
      { id: 1, nome: "Torino Lingotto", citta: "Torino" },
    ]);
    vi.spyOn(api, "getDashboardFlotta").mockResolvedValue({
      sede_id: 1,
      veicoli_totali: 1,
      veicoli_per_stato: { disponibile: 1 },
      veicoli: [
        { id: 1, sede_id: 1, tipo: "auto", targa: "TO001AA", stato: "disponibile", km: 100 },
      ],
      prenotazioni: [
        { id: 50, veicolo_id: 1, cliente_id: 1, inizio: "2027-01-10T09:00:00", fine: "2027-01-12T18:00:00", stato: "confermata" },
        { id: 51, veicolo_id: 1, cliente_id: 1, inizio: "2027-01-15T09:00:00", fine: "2027-01-16T18:00:00", stato: "in_corso" },
      ],
    });
    vi.spyOn(api, "getFermi").mockResolvedValue([]);
    vi.spyOn(api, "getDashboardManutenzioni").mockResolvedValue([]);
    vi.spyOn(api, "getDashboardTrasferimenti").mockResolvedValue([]);
    vi.spyOn(api, "getDashboardSegnalazioni").mockResolvedValue([]);
    vi.spyOn(api, "getDashboardComunicazioni").mockResolvedValue([]);
    vi.spyOn(api, "getKpiDaiRiepilogo").mockResolvedValue([]);
    vi.spyOn(api, "getKpiDaiSede").mockResolvedValue([]);
    vi.spyOn(api, "getPrevisioniDomanda").mockResolvedValue([]);
    vi.spyOn(api, "getMe").mockResolvedValue({
      id: 2, email: "operatore@example.test", ruolo: "operatore",
      cliente_id: null, sede_id: 1, mfa_attiva: false,
    });
  });

  afterEach(() => {
    clearSession();
    vi.restoreAllMocks();
  });

  it("apre il modale di check-in e invia km e carburante", async () => {
    const checkinSpy = vi.spyOn(api, "checkinPrenotazione").mockResolvedValue({} as never);
    renderDashboard();

    await waitFor(() => expect(screen.getByText("Operatività sede")).toBeInTheDocument());
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Check-in" })).toBeInTheDocument(),
    );
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Check-in" }));
    });

    const dialog = screen.getByRole("dialog", { name: "Check-in prenotazione" });
    await act(async () => {
      fireEvent.change(within(dialog).getByLabelText("Chilometri"), { target: { value: "105" } });
      fireEvent.change(within(dialog).getByLabelText("Carburante"), { target: { value: "80" } });
    });
    await act(async () => {
      fireEvent.click(within(dialog).getByRole("button", { name: /Conferma check-in/ }));
    });

    await waitFor(() => expect(checkinSpy).toHaveBeenCalledTimes(1));
    expect(checkinSpy).toHaveBeenCalledWith(
      TEST_JWT,
      50,
      expect.objectContaining({ km: 105, carburante: 80, foto_id: null }),
    );
  });

  it("carica la foto dell'ispezione e la passa come foto_id", async () => {
    vi.spyOn(api, "uploadFoto").mockResolvedValue({
      id: 9, nome_file: "abc.jpg", nome_originale: "ritiro.jpg",
      mime_type: "image/jpeg", dimensione: 1024, url: "/foto/9",
    });
    const checkinSpy = vi.spyOn(api, "checkinPrenotazione").mockResolvedValue({} as never);
    renderDashboard();

    await waitFor(() => expect(screen.getByText("Operatività sede")).toBeInTheDocument());
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Check-in" })).toBeInTheDocument(),
    );
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Check-in" }));
    });
    const dialog = screen.getByRole("dialog", { name: "Check-in prenotazione" });
    const file = new File([new Uint8Array([1, 2, 3])], "ritiro.jpg", { type: "image/jpeg" });
    await act(async () => {
      fireEvent.change(within(dialog).getByLabelText("Foto ispezione"), {
        target: { files: [file] },
      });
    });
    await waitFor(() =>
      expect(screen.getByText(/Allegata: ritiro\.jpg/)).toBeInTheDocument(),
    );

    await act(async () => {
      fireEvent.click(within(dialog).getByRole("button", { name: /Conferma check-in/ }));
    });
    await waitFor(() =>
      expect(checkinSpy).toHaveBeenCalledWith(
        TEST_JWT,
        50,
        expect.objectContaining({ foto_id: 9 }),
      ),
    );
  });

  it("il check-out espone la casella danni per le prenotazioni in corso", async () => {
    const checkoutSpy = vi.spyOn(api, "checkoutPrenotazione").mockResolvedValue({} as never);
    renderDashboard();

    await waitFor(() => expect(screen.getByText("Operatività sede")).toBeInTheDocument());
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Check-out" })).toBeInTheDocument(),
    );
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Check-out" }));
    });

    const dialog = screen.getByRole("dialog", { name: "Check-out prenotazione" });
    expect(within(dialog).getByLabelText("Danni rilevati")).toBeInTheDocument();
    await act(async () => {
      fireEvent.change(within(dialog).getByLabelText("Chilometri"), { target: { value: "140" } });
      fireEvent.click(within(dialog).getByRole("button", { name: /Conferma check-out/ }));
    });

    await waitFor(() => expect(checkoutSpy).toHaveBeenCalledTimes(1));
    expect(checkoutSpy).toHaveBeenCalledWith(
      TEST_JWT,
      51,
      expect.objectContaining({ km: 140, foto_id: null, danni_rilevati: false }),
    );
  });
});