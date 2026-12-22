import { defineConfig } from "@playwright/test";

// Runs against the production images. Start everything with: py -3.12 scripts/e2e.py
export default defineConfig({
  testDir: "e2e",
  // One at a time and in file order: the rate-limit test (last) uses up this computer's checks.
  workers: 1,
  timeout: 30_000,
  forbidOnly: true,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_WEB_URL ?? "http://localhost:3100",
    browserName: "chromium",
    // A small Android phone.
    viewport: { width: 360, height: 740 },
    isMobile: true,
    hasTouch: true,
    locale: "en-IN",
    trace: "retain-on-failure",
  },
});
