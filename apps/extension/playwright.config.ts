import { defineConfig } from "@playwright/test";

// Needs the local API and a local build: npm run build:local
export default defineConfig({
  testDir: "e2e",
  // One worker: every check counts toward the local API's hourly limit.
  workers: 1,
  timeout: 30_000,
  reporter: "list",
});
