import { defineConfig } from "@playwright/test";

/**
 * E2E Playwright (backlog §9.4).
 *
 * I test con tag @demo non richiedono backend (sessione dimostrativa in
 * memoria): girano contro un frontend servito (dev server o container).
 * I test con tag @stack richiedono l'API su E2E_API_URL (default
 * http://localhost:8000) e si auto-escludono se non raggiungibile.
 *
 * Uso locale (stack già attivo su :3000/:8000):
 *   bunx playwright install chromium
 *   bun run test:e2e            # tutti i test disponibili
 *   bun run test:e2e:demo       # solo smoke demo, senza stack
 */
const baseUrl = process.env.E2E_BASE_URL;

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  expect: { timeout: 10_000 },
  fullyParallel: true,
  retries: 0,
  reporter: [["list"]],
  // Senza E2E_BASE_URL il config avvia (o riusa) il dev server: è il percorso
  // di CI e di chi non ha lo stack attivo. Con E2E_BASE_URL impostato si
  // punta a un frontend già servito (container su :3000) senza webServer.
  webServer: baseUrl
    ? undefined
    : {
        command: "bun run dev --port 5199 --strictPort",
        url: "http://localhost:5199",
        reuseExistingServer: true,
        timeout: 120_000,
      },
  use: {
    baseURL: baseUrl ?? "http://localhost:5199",
    headless: true,
    trace: "retain-on-failure",
  },
});