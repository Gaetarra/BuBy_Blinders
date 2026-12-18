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
    vi.spyOn(api, "getKpiDaiSede").mockResolvedValue([]);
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
    vi.spyOn(api, "getDashboardSegnalazioni").mockResolvedValue([
      {
        id: 41,
        veicolo_id: 1,
        veicolo: { id: 1, sede_id: 1, tipo: "auto", targa: "TO001AA", stato: "disponibile", km: 12000 },
        cliente_id: 3,
        categoria: "guasto",
        oggetto: "Batteria scarica",
        canale: "whatsapp",
        testo: "La batteria non si ricarica oltre il 10%.",
        creato_il: "2027-01-09T11:00:00",
        foto_ids: [],
        classificazione: {
          id: 501,
          segnalazione_id: 41,
          categoria_prevista: "guasto",
          urgenza_prevista: "alta",
          confidence_score: 0.44,
          modello_utilizzato: "tfidf_logreg_v1",
          features_estratte: { categoria_dettagliata: "guasto_elettrico_batteria", sintesi: "Batteria ferma al 10%." },
          creato_il: "2027-01-09T11:01:00",
          validato_da: null,
          validato_il: null,
          categoria_reale: null,
        },
      },
    ]);
    vi.spyOn(api, "getDashboardComunicazioni").mockResolvedValue([
      {
        id: 61,
        sede_id: 1,
        veicolo_id: 2,
        testo: "Controllare pressione gomme prima della consegna",
        stato: "aperta",
        creato_da_id: 2,
        assegnato_a_id: null,
        creato_il: "2027-01-09T09:30:00",
      },
    ]);
    vi.spyOn(api, "getOperatori").mockResolvedValue([
      { id: 2, email: "operatore.lingotto@buby.it", sede_id: 1 },
    ]);
  });

  afterEach(() => {
    clearSession();
    vi.restoreAllMocks();
  });

  it("collega tutte le voci della sidebar a sezioni presenti nel DOM", async () => {
    const { container } = renderDashboard();

    await waitFor(() => expect(screen.getByText("Gestione utenti")).toBeInTheDocument());

    for (const href of ["#panoramica", "#flotta", "#prenotazioni", "#manutenzioni", "#trasferimenti", "#segnalazioni", "#comunicazioni", "#utenti"]) {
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
    expect(screen.queryByLabelText("Testo comunicazione interna")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Rientro in servizio/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Completa" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Valida" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Prendi in carico/ })).not.toBeInTheDocument();
  });

  it("mostra tasso di utilizzo nei KPI, cerca e valida segnalazioni ML e gestisce comunicazioni interne", async () => {
    vi.spyOn(api, "getKpiDaiRiepilogo").mockResolvedValue([
      {
        sede_id: 1,
        sede_nome: "Torino Lingotto",
        mese: "2026-10",
        n_veicoli: 52,
        noleggi_effettivi: 310,
        ricavi_eur: 54000,
        tasso_utilizzo: 50.6,
        giorni_fermo: 210,
        tasso_annullamento: 12.2,
        valutazione_media: 4.1,
      },
    ]);
    const validaSpy = vi.spyOn(api, "validaClassificazione").mockResolvedValue({
      id: 501,
      segnalazione_id: 41,
      categoria_prevista: "guasto",
      urgenza_prevista: "media",
      confidence_score: 0.44,
      modello_utilizzato: "tfidf_logreg_v1",
      creato_il: "2027-01-09T11:01:00",
      validato_da: 1,
      validato_il: "2027-01-09T12:00:00",
      categoria_reale: "danno",
    });
    const creaComSpy = vi.spyOn(api, "createComunicazioneInterna").mockResolvedValue({
      id: 62,
      sede_id: 1,
      veicolo_id: null,
      testo: "Spostare 2 auto da Alba",
      stato: "aperta",
      creato_da_id: 1,
      assegnato_a_id: null,
      creato_il: "2027-01-09T12:00:00",
    });
    const assegnaComSpy = vi.spyOn(api, "assegnaComunicazioneInterna").mockResolvedValue({
      id: 61,
      sede_id: 1,
      veicolo_id: 2,
      testo: "Controllare pressione gomme prima della consegna",
      stato: "presa_in_carico",
      creato_da_id: 2,
      assegnato_a_id: 2,
      creato_il: "2027-01-09T09:30:00",
    });

    renderDashboard();

    // Tasso utilizzo visibile nelle KPI card
    await waitFor(() => expect(screen.getByText("50.6%")).toBeInTheDocument());
    expect(screen.getByText("Utilizzo flotta")).toBeInTheDocument();

    // Segnalazioni: ricerca ?q= e validazione ML
    const segSection = document.getElementById("segnalazioni")!;
    await waitFor(() => expect(within(segSection).getByText("Batteria ferma al 10%.")).toBeInTheDocument());
    await act(async () => {
      fireEvent.change(within(segSection).getByLabelText("Cerca segnalazioni"), { target: { value: "batteria" } });
    });
    await waitFor(() =>
      expect(api.getDashboardSegnalazioni).toHaveBeenCalledWith(
        TEST_JWT,
        1,
        expect.objectContaining({ q: "batteria" }),
      ),
    );
    await act(async () => {
      fireEvent.change(within(segSection).getByLabelText("Categoria reale segnalazione 41"), { target: { value: "danno" } });
      fireEvent.change(within(segSection).getByLabelText("Urgenza reale segnalazione 41"), { target: { value: "media" } });
    });
    await act(async () => {
      fireEvent.click(within(segSection).getByRole("button", { name: "Valida" }));
    });
    await waitFor(() =>
      expect(validaSpy).toHaveBeenCalledWith(TEST_JWT, 41, { categoria_reale: "danno", urgenza_reale: "media" }),
    );

    // Comunicazioni interne: invio nota e assegnazione
    const comSection = document.getElementById("comunicazioni")!;
    await waitFor(() => expect(within(comSection).getByText("Controllare pressione gomme prima della consegna")).toBeInTheDocument());
    await act(async () => {
      fireEvent.change(within(comSection).getByLabelText("Testo comunicazione interna"), {
        target: { value: "Spostare 2 auto da Alba" },
      });
    });
    await act(async () => {
      fireEvent.click(within(comSection).getByRole("button", { name: /Invia nota/ }));
    });
    await waitFor(() =>
      expect(creaComSpy).toHaveBeenCalledWith(
        TEST_JWT,
        expect.objectContaining({ testo: "Spostare 2 auto da Alba", sede_id: 1 }),
      ),
    );
    await act(async () => {
      fireEvent.change(within(comSection).getByLabelText("Assegnatario comunicazione 61"), { target: { value: "2" } });
    });
    await waitFor(() => expect(assegnaComSpy).toHaveBeenCalledWith(TEST_JWT, 61, 2));
  });

  it("mostra i KPI economici DAI della propria sede anche all'operatore", async () => {
    clearSession();
    saveSession({
      token: TEST_JWT,
      user: { id: 2, email: "operatore.lingotto@buby.it", ruolo: "operatore", cliente_id: null, sede_id: 1 },
    });
    const riepilogoSpy = vi.spyOn(api, "getKpiDaiRiepilogo").mockResolvedValue([]);
    const kpiSedeSpy = vi.spyOn(api, "getKpiDaiSede").mockResolvedValue([
      {
        id: 65,
        sede_id: 1,
        sede_codice: "TOR",
        sede_nome: "Torino Lingotto",
        mese: "2026-11",
        n_veicoli: 52,
        noleggi_totali: 108,
        noleggi_effettivi: 93,
        ricavi_eur: 11167,
        ricavo_medio_eur: 134.54,
        giorni_noleggiati: 240,
        giorni_flotta: 520,
        giorni_fermo: 23,
        tasso_utilizzo: 46.15,
        tasso_utilizzo_netto: 48.29,
        tasso_annullamento: 13.89,
        tasso_no_show: 2.78,
        interventi_manutenzione: 9,
        costo_manutenzione_eur: 4208.68,
        valutazione_media: 4.09,
        importato_il: "2026-12-17T16:07:43",
      },
    ]);

    renderDashboard();

    await waitFor(() => expect(screen.getByText("KPI economici della sede")).toBeInTheDocument());
    expect(kpiSedeSpy).toHaveBeenCalledWith(TEST_JWT, 1, 1);
    expect(riepilogoSpy).not.toHaveBeenCalled();
    expect(screen.getByText("46.1%")).toBeInTheDocument();
    expect(screen.getByText("4.09")).toBeInTheDocument();
    expect(screen.getByText("Export team DAI · 2026-11")).toBeInTheDocument();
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

        const sezioni = ["panoramica", "flotta", "prenotazioni", "manutenzioni", "trasferimenti", "segnalazioni", "comunicazioni", ...(ruolo === "admin" ? ["utenti"] : [])];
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
