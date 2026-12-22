import AxeBuilder from "@axe-core/playwright";
import { test as base, expect, type Page } from "@playwright/test";

export const API_URL = process.env.E2E_API_URL ?? "http://localhost:8100";

// Every test also fails if the browser blocked something because of our security policy, or if a
// page crashed.
export const test = base.extend<{ watchPage: void }>({
  watchPage: [
    async ({ page }, use) => {
      const problems: string[] = [];
      page.on("console", (message) => {
        if (/content security policy/i.test(message.text())) problems.push(message.text());
      });
      page.on("pageerror", (error) => problems.push(error.message));
      await use();
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

/** Fits a 360 px phone without sideways scrolling, and has no automatic accessibility findings. */
export async function expectGoodPage(page: Page) {
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(extra, "sideways scrolling in pixels").toBeLessThanOrEqual(0);
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(", ")}`)).toEqual([]);
}

export async function checkOffer(page: Page, text: string) {
  await page.goto("/");
  await page.getByLabel("Paste the offer message or email").fill(text);
  await page.getByRole("button", { name: "Check this offer" }).tap();
  await page.waitForURL(/\/report\//);
}

/** Waits for the finished report and checks its risk badge. */
export async function expectLevel(page: Page, level: string, label: string) {
  await expect(page.locator(`[data-level="${level}"]`)).toContainText(label, { timeout: 15_000 });
}
