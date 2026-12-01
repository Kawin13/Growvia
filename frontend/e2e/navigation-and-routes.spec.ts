import { expect, test } from "@playwright/test";

const BASE_URL = process.env.GROWVIA_URL ?? "https://growvia-eight.vercel.app";

test.describe("Growvia Reorganized Navigation & Public Routes", () => {
  test("public routes and Discover subnav work cleanly", async ({ page }) => {
    await page.goto(`${BASE_URL}/discover`);
    await expect(
      page.getByRole("heading", { name: /Find Students to Learn & Build With/i })
    ).toBeVisible();

    await page.getByRole("link", { name: "Explore Skills" }).click();
    await expect(page).toHaveURL(/\/skills$/);
    await expect(
      page.getByRole("heading", { name: /Explore Skills Catalogue/i })
    ).toBeVisible();

    await page.getByRole("link", { name: "Quick Help" }).first().click();
    await expect(page).toHaveURL(/\/quick-help$/);

    await page.getByRole("link", { name: "Colleges" }).first().click();
    await expect(page).toHaveURL(/\/colleges$/);
  });

  test("protected routes redirect unauthenticated users to /sign-in", async ({ page }) => {
    for (const path of ["/dashboard", "/learning", "/requests", "/growth", "/settings", "/admin", "/mod"]) {
      await page.goto(`${BASE_URL}${path}`);
      await expect(page).toHaveURL(/\/sign-in/);
    }
  });

  test("invalid route renders Not Found page", async ({ page }) => {
    await page.goto(`${BASE_URL}/nonexistent-route-check`);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  });

  test("mobile viewport has no horizontal overflow on Discover", async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto(`${BASE_URL}/discover`);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth
    );
    expect(overflow).toBe(false);
  });
});
