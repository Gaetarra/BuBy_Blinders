import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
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

import { Route as SegnalazioniRoute } from "@/routes/clienti/segnalazioni";
import { Route as DashboardRoute } from "@/routes/dashboard";
import { clearSession, saveSession } from "@/lib/session";
import * as api from "@/lib/api";

const TEST_JWT = `eyJhbGciOiJIUzI1NiJ9.${btoa(JSON.stringify({ exp: 4_000_000_000 }))}.sig`;

function renderRoute(Route: typeof SegnalazioniRoute, path: string) {
  const component = Route.options.component;
  if (!component) throw new Error("component di rotta non definito");
  const rootTestRoute = createRootRoute({ component: () => <Outlet /> });
  const testRoute = createRoute({
    getParentRoute: () => rootTestRoute,
    path,
    component,
  });
  const router = createRouter({
    routeTree: rootTestRoute.addChildren([testRoute]),
    history: createMemoryHistory({ initialEntries: [path] }),
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("Wizard segnalazioni: upload foto", () => {
  beforeEach(() => {
    saveSession({
      token: TEST_JWT,
      user: {
        id: 1,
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

  it("carica le foto su /foto e le allega alla segnalazione con foto_ids", async () => {
    vi.spyOn(api, "getMyPrenotazioni").mockResolvedValue([
      {
        id: 10,
        veicolo_id: 1,
        cliente_id: 1,
        inizio: "2026-12-01T09:00:00",
        fine: "2026-12-05T18:00:00",
        stato: "conclusa",
        veicolo: {
          id: 1,
          sede_id: 1,
          tipo: "auto",
          targa: "TO001AA",
          stato: "disponibile",
          km: 100,
        },
      },
    ]);
    vi.spyOn(api, "getMieSegnalazioni").mockResolvedValue([]);
    const uploadSpy = vi.spyOn(api, "uploadFoto").mockResolvedValue({
      id: 77,
      nome_file: "abc.jpg",
      nome_originale: "danno.jpg",
      mime_type: "image/jpeg",
      dimensione: 1024,
      url: "/foto/77",
    });
    const createSpy = vi.spyOn(api, "createSegnalazione").mockResolvedValue({
      id: 5,
      veicolo_id: 1,
      cliente_id: 1,
      categoria: "danno",
      testo: "Graffio portiera",
      creato_il: "2026-12-15T10:00:00",
      foto_ids: [77],
    });

    renderRoute(SegnalazioniRoute, "/clienti/segnalazioni");

    await waitFor(() =>
      expect(screen.getByText("TO001AA")).toBeInTheDocument(),
    );
    await act(async () => {
      fireEvent.click(screen.getByText("Seleziona"));
    });

    await act(async () => {
      fireEvent.change(
        screen.getByPlaceholderText(/Descrivi dettagliatamente/),
        {
          target: { value: "Graffio portiera" },
        },
      );
    });
    const file = new File([new Uint8Array([1, 2, 3])], "danno.jpg", {
      type: "image/jpeg",
    });
    await act(async () => {
      fireEvent.change(screen.getByLabelText(/Clicca o trascina le foto qui/), {
        target: { files: [file] },
      });
    });

    await act(async () => {
      fireEvent.click(
        screen.getByRole("button", { name: /Invia segnalazione/ }),
      );
    });

    await waitFor(() => expect(uploadSpy).toHaveBeenCalledTimes(1));
    expect(uploadSpy).toHaveBeenCalledWith(TEST_JWT, file);
    await waitFor(() => expect(createSpy).toHaveBeenCalledTimes(1));
    expect(createSpy).toHaveBeenCalledWith(
      TEST_JWT,
      expect.objectContaining({
        veicolo_id: 1,
        categoria: "danno",
        testo: "Graffio portiera",
        foto_ids: [77],
      }),
    );
    await waitFor(() =>
      expect(
        screen.getByText(/Segnalazione inviata con successo/),
      ).toBeInTheDocument(),
    );
  });
});

describe("Dashboard admin: gestione utenti", () => {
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
      veicoli_totali: 0,
      veicoli_per_stato: {},
      veicoli: [],
      prenotazioni: [],
    });
    vi.spyOn(api, "getFermi").mockResolvedValue([]);
    vi.spyOn(api, "getDashboardManutenzioni").mockResolvedValue([]);
    vi.spyOn(api, "getDashboardTrasferimenti").mockResolvedValue([]);
    vi.spyOn(api, "getDashboardSegnalazioni").mockResolvedValue([]);
    vi.spyOn(api, "getDashboardComunicazioni").mockResolvedValue([]);
    vi.spyOn(api, "getOperatori").mockResolvedValue([]);
    vi.spyOn(api, "getKpiDaiRiepilogo").mockResolvedValue([]);
    vi.spyOn(api, "getPrevisioniDomanda").mockResolvedValue([]);
  });

  afterEach(() => {
    clearSession();
    vi.restoreAllMocks();
  });

  it("elenca gli utenti, cambia ruolo e crea un operatore", async () => {
    vi.spyOn(api, "getUtenti").mockResolvedValue([
      {
        id: 1,
        email: "admin@buby.it",
        ruolo: "admin",
        cliente_id: null,
        sede_id: null,
      },
      {
        id: 2,
        email: "op@buby.it",
        ruolo: "operatore",
        cliente_id: null,
        sede_id: 1,
      },
    ]);
    const aggiornaSpy = vi.spyOn(api, "aggiornaUtente").mockResolvedValue({
      id: 2,
      email: "op@buby.it",
      ruolo: "admin",
      cliente_id: null,
      sede_id: null,
    });
    const creaSpy = vi.spyOn(api, "createUtente").mockResolvedValue({
      id: 3,
      email: "nuovo@buby.it",
      ruolo: "operatore",
      cliente_id: null,
      sede_id: 2,
    });

    renderRoute(
      DashboardRoute as unknown as typeof SegnalazioniRoute,
      "/dashboard",
    );

    await waitFor(() =>
      expect(screen.getByText("Gestione utenti")).toBeInTheDocument(),
    );
    await waitFor(() =>
      expect(screen.getByText("op@buby.it")).toBeInTheDocument(),
    );

    // Cambio ruolo dell'operatore
    await act(async () => {
      fireEvent.change(screen.getByLabelText("Ruolo op@buby.it"), {
        target: { value: "admin" },
      });
    });
    await waitFor(() =>
      expect(aggiornaSpy).toHaveBeenCalledWith(
        TEST_JWT,
        2,
        expect.objectContaining({
          email: "op@buby.it",
          ruolo: "admin",
          password: null,
        }),
      ),
    );

    // Creazione di un nuovo operatore con sede
    await act(async () => {
      fireEvent.change(screen.getByLabelText("Email nuovo utente"), {
        target: { value: "nuovo@buby.it" },
      });
      fireEvent.change(screen.getByLabelText("Password nuovo utente"), {
        target: { value: "password123" },
      });
      fireEvent.change(screen.getByLabelText("Sede nuovo operatore"), {
        target: { value: "2" },
      });
    });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Crea utente/ }));
    });
    await waitFor(() =>
      expect(creaSpy).toHaveBeenCalledWith(
        TEST_JWT,
        expect.objectContaining({
          email: "nuovo@buby.it",
          ruolo: "operatore",
          sede_id: 2,
        }),
      ),
    );
  });

  it("non mostra la sezione utenti a chi non è admin", async () => {
    clearSession();
    saveSession({
      token: TEST_JWT,
      user: {
        id: 4,
        email: "ceo@buby.it",
        ruolo: "ceo",
        cliente_id: null,
        sede_id: null,
      },
    });
    vi.spyOn(api, "getUtenti").mockResolvedValue([]);
    renderRoute(
      DashboardRoute as unknown as typeof SegnalazioniRoute,
      "/dashboard",
    );
    await waitFor(() =>
      expect(screen.getByText("Panoramica flotta")).toBeInTheDocument(),
    );
    expect(screen.queryByText("Gestione utenti")).not.toBeInTheDocument();
  });
});
