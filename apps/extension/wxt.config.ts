import { defineConfig } from "wxt";
import { addressesFor } from "./lib/config";

export default defineConfig({
  modules: ["@wxt-dev/module-react"],
  // Every import is written out, so it is clear where each name comes from.
  imports: false,
  manifest: ({ mode }) => ({
    name: mode === "production" ? "HireSafe" : "HireSafe (local)",
    description: "Select a job or internship message and check it for scam warning signs.",
    // sidePanel.open() needs Chrome 116.
    minimum_chrome_version: "116",
    // WXT adds "sidePanel" because there is a sidepanel entrypoint.
    permissions: ["activeTab", "contextMenus", "scripting"],
    // A toolbar icon without a popup. Clicking it opens the panel and gives access to that page.
    action: { default_title: "Open HireSafe" },
    // Lets our own pages call the API without changing its CORS settings.
    host_permissions: [`${addressesFor(mode).api}/*`],
  }),
});
