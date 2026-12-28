// Starts a real browser with the local build. Used by every browser test.
import { fileURLToPath } from "node:url";
import { chromium, type BrowserContext, type Worker } from "@playwright/test";

const BUILD = fileURLToPath(new URL("../.output/chrome-mv3-dev", import.meta.url));

export async function launch(): Promise<{
  context: BrowserContext;
  background: Worker;
  panelUrl: string;
}> {
  const context = await chromium.launchPersistentContext("", {
    channel: "chromium",
    args: [
      // Lets a test click the toolbar icon through Chrome's debugging tools.
      "--enable-unsafe-extension-debugging",
      `--disable-extensions-except=${BUILD}`,
      `--load-extension=${BUILD}`,
    ],
  });
  const background = context.serviceWorkers()[0] ?? (await context.waitForEvent("serviceworker"));
  const panelUrl = `chrome-extension://${new URL(background.url()).host}/sidepanel.html`;
  return { context, background, panelUrl };
}
