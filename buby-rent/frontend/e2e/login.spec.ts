/**
 * E2E del login staff contro lo stack reale (tag @stack): il describe si
 * auto-esclude se l'API non è raggiungibile, così `bun run test:e2e` resta
 * verde anche senza stack attivo. Le credenziali dell'admin si passano via
 * E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD (mai nel repository).
 */
import { expect, test } from "@playwright/test";

const API_URL = process.env.E2E_API_URL ?? "http://localhost:8000";

test.describe("login staff @stack", () => {
  test.beforeAll(async ({ request }) => {
    const risposta = await request.get(`${API_URL}/health`).catch(() => null);
    test.skip(!risposta?.ok(), "API non raggiungibile: stack non attivo");
  });

  test("credenziali errate mostrano un errore e non entrano in dashboard @stack", async ({
    page,
  }) => {
    await page.goto("/");
    await page.waitForLoadState("networkidle"); // hydration SSR prima di riempire i campi
    await page.locator('input[type="email"]').fill("e2e-errato@buby.it");
    await page.locator('input[type="password"]').fill("password-sbagliata");
    await page.getByRole("button", { name: /Accedi/ }).click();

    await expect(page.getByRole("alert")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Accedi" })).toBeVisible();
  });

  test("admin entra in dashboard con le credenziali da ambiente @stack", async ({ page }) => {
    const email = process.env.E2E_ADMIN_EMAIL;
    const password = process.env.E2E_ADMIN_PASSWORD;
    test.skip(!email || !password, "E2E_ADMIN_EMAIL/E2E_ADMIN_PASSWORD non impostati");

    await page.goto("/");
    await page.waitForLoadState("networkidle");
    await page.locator('input[type="email"]').fill(email!);
    await page.locator('input[type="password"]').fill(password!);
    await page.getByRole("button", { name: /Accedi/ }).click();

    // con MFA attivo il login si ferma al passo del codice: in quel caso il
    // test non è valido per queste credenziali (skip esplicito)
    const passoMfa = page.getByRole("button", { name: /Verifica/ });
    if (await passoMfa.isVisible().catch(() => false)) {
      test.skip(true, "account con MFA attivo: usare un account senza MFA");
    }
    await expect(page.getByRole("heading", { name: /Panoramica flotta/ })).toBeVisible();
  });
});