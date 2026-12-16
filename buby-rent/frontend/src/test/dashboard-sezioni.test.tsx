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
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("Dashboard admin: sidebar e sezioni operative", () => {
  beforeEach(() => {
    saveSession({
      token: TEST_JWT,
      user: {
        id: 1,
        email: "admin@buby.it",
        ruolo: "admin",
        cliente_id: null,
        sede_id: null,
      },
    });
    vi.spyOn(api, "getSedi").mockResolvedValue([
      { id: 1, nome: "Torino Lingotto", citta: "Torino" },
      { id: 2, nome: "Alba", citta: "Alba" },
    ]);
    vi.spyOn(api, "getDashboardFlotta").mockResolvedValue({
      sede_id: 1,
      veicoli_totali: 2,
      veicoli_per_stato: { disponibile: 1, in_manutenzione: 1 },
      veicoli: [
        { id: 1, sede_id: 1, tipo: "auto", targa: "TO001AA", stato: "disponibile", km: 12000 },
        { id: 2, sede_id: 1, tipo: "furgone", targa: "TO002BB", stato: "in_manutenzione", km: 45000 },
      ],
      prenotazioni: [
        { id: 10, veicolo_id: 1, cliente_id: 3, inizio: "2027-01-10T09:00:00", fine: "2027-01-12T18:00:00", stato: "confermata" },
      ],
    });
    vi.spyOn(api, "getFermi").mockResolvedValue([]);
    vi.spyOn(api, "getKpiDaiRiepilogo").mockResolvedValue([]);
    vi.spyOn(api, "getPrevisioniDomanda").mockResolvedValue([]);
    vi.spyOn(api, "getMe").mockResolvedValue({
      id: 1,
      email: "admin@buby.it",
      ruolo: "admin",
      cliente_id: null,
      sede_id: null,
      mfa_attiva: false,
    });
    vi.spyOn(api, "getUtenti").mockResolvedValue([]);
    vi.spyOn(api, "getDashboardManutenzioni").mockResolvedValue([
      {
        id: 21,
        veicolo_id: 2,
        veicolo: { id: 2, sede_id: 1, tipo: "furgone", targa: "TO002BB", stato: "in_manutenzione", km: 45000 },
        descrizione: "Tagliando freni",
        stato: "in_corso",
        inizio: "2027-01-08T08:00:00",
        fine: null,
      },
    ]);
    vi.spyOn(api, "getDashboardTrasferimenti").mockResolvedValue([
      {
        id: 31,
        veicolo_id: 1,
        veicolo: { id: 1, sede_id: 1, tipo: "auto", targa: "TO001AA", stato: "in_trasferimento", km: 12000 },
        sede_origine_id: 1,
        sede_destinazione_id: 2,
        inizio: "2027-01-09T10:00:00",
        fine: null,
        stato: "programmato",
        note: "Ribilanciamento",
      },
    ]);
  });

  afterEach(() => {
    clearSession();
    vi.restoreAllMocks();
  });

  it("collega tutte le voci della sidebar a sezioni presenti nel DOM", async () => {
    const { container } = renderDashboard();

    await waitFor(() => expect(screen.getByText("Gestione utenti")).toBeInTheDocument());

    for (const href of ["#panoramica", "#flotta", "#prenotazioni", "#manutenzioni", "#trasferimenti", "#utenti"]) {
      const link = container.querySelector(`aside nav a[href="${href}"]`);
      expect(link).not.toBeNull();
      expect(container.querySelector(href)).not.toBeNull();
    }
  });

  it("filtra le prenotazioni storiche e gestisce manutenzioni e trasferimenti", async () => {
    const prenSpy = vi.spyOn(api, "getDashboardPrenotazioni").mockResolvedValue([
      {
        id: 99,
        veicolo_id: 1,
        veicolo: { id: 1, sede_id: 1, tipo: "auto", targa: "TO001AA", stato: "disponibile", km: 12000 },
        cliente_id: 3,
        inizio: "2026-12-01T09:00:00",
        fine: "2026-12-03T18:00:00",
        stato: "conclusa",
      },
    ]);
    const creaManutSpy = vi.spyOn(api, "createManutenzione").mockResolvedValue({
      id: 22,
      veicolo_id: 1,
      descrizione: "Sostituzione gomme",
      stato: "programmata",
      inizio: "2027-01-20T09:00:00",
      fine: null,
    });
    const rientroSpy = vi.spyOn(api, "rientroServizioVeicolo").mockResolvedValue({
      id: 2, sede_id: 1, tipo: "furgone", targa: "TO002BB", stato: "disponibile", km: 45000,
    });
    const creaTrasfSpy = vi.spyOn(api, "createTrasferimento").mockResolvedValue({
      id: 32,
      veicolo_id: 1,
      sede_origine_id: 1,
      sede_destinazione_id: 2,
      inizio: "2027-01-21T09:00:00",
      fine: null,
      stato: "programmato",
      note: "Richiesta Alba",
    });
    const statoTrasfSpy = vi.spyOn(api, "aggiornaStatoTrasferimento").mockResolvedValue({
      id: 31,
      veicolo_id: 1,
      sede_origine_id: 1,
      sede_destinazione_id: 2,
      inizio: "2027-01-09T10:00:00",
      fine: "2027-01-09T12:00:00",
      stato: "completato",
      note: "Ribilanciamento",
    });

    renderDashboard();

    await waitFor(() => expect(screen.getByText("Tagliando freni")).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText("Ribilanciamento")).toBeInTheDocument());

    // Filtro prenotazioni concluse -> chiama GET /dashboard/prenotazioni
    await act(async () => {
      fireEvent.change(screen.getByLabelText("Filtra stato prenotazioni"), { target: { value: "conclusa" } });
    });
    await waitFor(() => expect(prenSpy).toHaveBeenCalledWith(TEST_JWT, 1, "conclusa", 50));
    await waitFor(() => expect(screen.getByText("#99")).toBeInTheDocument());

    // Creazione manutenzione e rientro in servizio
    const manutSection = document.getElementById("manutenzioni")!;
    await act(async () => {
      fireEvent.change(within(manutSection).getByLabelText("Veicolo manutenzione"), { target: { value: "1" } });
      fireEvent.change(within(manutSection).getByLabelText("Descrizione manutenzione"), {
        target: { value: "Sostituzione gomme" },
      });
    });
    await act(async () => {
      fireEvent.click(within(manutSection).getByRole("button", { name: /Registra/ }));
    });
    await waitFor(() =>
      expect(creaManutSpy).toHaveBeenCalledWith(
        TEST_JWT,
        1,
        expect.objectContaining({ descrizione: "Sostituzione gomme", stato: "programmata" }),
      ),
    );

    await act(async () => {
      fireEvent.click(within(manutSection).getByRole("button", { name: /Rientro in servizio/ }));
    });
    await waitFor(() => expect(rientroSpy).toHaveBeenCalledWith(TEST_JWT, 2));

    // Creazione trasferimento e completamento di quello esistente
    const trasfSection = document.getElementById("trasferimenti")!;
    await act(async () => {
      fireEvent.change(within(trasfSection).getByLabelText("Veicolo trasferimento"), { target: { value: "1" } });
    });
    await act(async () => {
      fireEvent.change(within(trasfSection).getByLabelText("Sede destinazione trasferimento"), {
        target: { value: "2" },
      });
      fireEvent.change(within(trasfSection).getByLabelText("Note trasferimento"), {
        target: { value: "Richiesta Alba" },
      });
    });
    await act(async () => {
      fireEvent.click(within(trasfSection).getByRole("button", { name: /Programma/ }));
    });
    await waitFor(() =>
      expect(creaTrasfSpy).toHaveBeenCalledWith(
        TEST_JWT,
        1,
        expect.objectContaining({ sede_destinazione_id: 2, stato: "programmato", note: "Richiesta Alba" }),
      ),
    );

    await act(async () => {
      fireEvent.click(within(trasfSection).getByRole("button", { name: "Completa" }));
    });
    await waitFor(() => expect(statoTrasfSpy).toHaveBeenCalledWith(TEST_JWT, 31, "completato"));
  });

  it("mostra le tre sezioni in sola lettura per il CEO senza form né azioni", async () => {
    clearSession();
    saveSession({
      token: TEST_JWT,
      user: { id: 4, email: "ceo@buby.it", ruolo: "ceo", cliente_id: null, sede_id: null },
    });

    renderDashboard();

    await waitFor(() => expect(screen.getByText("Tagliando freni")).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText("Ribilanciamento")).toBeInTheDocument());

    expect(screen.queryByLabelText("Descrizione manutenzione")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Sede destinazione trasferimento")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Rientro in servizio/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Completa" })).not.toBeInTheDocument();
  });

  it.each([
    { ruolo: "admin", sede_id: null, targetDown: "utenti", targetUp: "flotta" },
    { ruolo: "ceo", sede_id: null, targetDown: "trasferimenti", targetUp: "prenotazioni" },
    { ruolo: "operatore", sede_id: 1, targetDown: "manutenzioni", targetUp: "panoramica" },
  ] as const)(
    "aggiorna la voce attiva della sidebar allo scorrimento su e giù ($ruolo)",
    async ({ ruolo, sede_id, targetDown, targetUp }) => {
      clearSession();
      saveSession({
        token: TEST_JWT,
        user: { id: 10, email: `${ruolo}@buby.it`, ruolo, cliente_id: null, sede_id },
      });
      vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => {
        cb(0);
        return 1;
      });
      let scrollYVal = 0;
      const scrollYOrig = Object.getOwnPropertyDescriptor(window, "scrollY");
      Object.defineProperty(window, "scrollY", {
        configurable: true,
        get: () => scrollYVal,
      });

      try {
        const { container } = renderDashboard();
        await waitFor(() => expect(container.querySelector(`aside nav a[href="#${targetDown}"]`)).not.toBeNull());

        const sezioni = ["panoramica", "flotta", "prenotazioni", "manutenzioni", "trasferimenti", ...(ruolo === "admin" ? ["utenti"] : [])];
        const posizioni: Record<string, number> = {};
        sezioni.forEach((id, i) => {
          posizioni[id] = i * 500;
          const el = document.getElementById(id);
          if (el) {
            vi.spyOn(el, "getBoundingClientRect").mockImplementation(() => ({
              top: (posizioni[id] ?? 0) - scrollYVal,
              bottom: (posizioni[id] ?? 0) - scrollYVal + 400,
              left: 0,
              right: 800,
              width: 800,
              height: 400,
              x: 0,
              y: (posizioni[id] ?? 0) - scrollYVal,
              toJSON: () => ({}),
            }));
          }
        });

        expect(container.querySelector('aside nav a[aria-current="location"]')?.getAttribute("href")).toBe("#panoramica");

        // Scorre verso il basso fino a targetDown
        scrollYVal = (posizioni[targetDown] ?? 0) - 80;
        await act(async () => {
          fireEvent.scroll(window);
        });
        expect(container.querySelector('aside nav a[aria-current="location"]')?.getAttribute("href")).toBe(`#${targetDown}`);

        // Risale verso l'alto fino a targetUp
        scrollYVal = targetUp === "panoramica" ? 0 : (posizioni[targetUp] ?? 0) - 80;
        await act(async () => {
          fireEvent.scroll(window);
        });
        expect(container.querySelector('aside nav a[aria-current="location"]')?.getAttribute("href")).toBe(`#${targetUp}`);
      } finally {
        if (scrollYOrig) Object.defineProperty(window, "scrollY", scrollYOrig);
        else Object.defineProperty(window, "scrollY", { configurable: true, value: 0 });
      }
    },
  );
});
