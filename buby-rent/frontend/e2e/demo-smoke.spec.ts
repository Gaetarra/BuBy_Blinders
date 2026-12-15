/**
 * Smoke E2E della sessione dimostrativa: non tocca backend né database,
 * quindi è usabile in CI senza stack (basta il frontend servito).
 */
import { expect, test } from "@playwright/test";

test("la pagina di accesso si apre e la modalità demo arriva alla dashboard @demo", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Accedi" })).toBeVisible();
  // TanStack Start è SSR+hydration: senza attendere il hydration il click
  // arriva su un bottone ancora privo di handler
  await page.waitForLoadState("networkidle");

  await page.getByRole("button", { name: /Esplora con dati dimostrativi/ }).click();

  await expect(page.getByRole("heading", { name: /Panoramica flotta/ })).toBeVisible();
  await expect(page.getByText("Veicoli in flotta")).toBeVisible();
  await expect(page.getByText("Dati dimostrativi", { exact: true })).toBeVisible();
});