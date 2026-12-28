// Starts a real browser with one of our builds. Used by every browser test.
import { fileURLToPath } from "node:url";
import { chromium, type BrowserContext, type Page, type Worker } from "@playwright/test";

const FOLDERS = { local: "chrome-mv3-dev", production: "chrome-mv3" };

export type Browser = { context: BrowserContext; background: Worker; panelUrl: string };

export async function launch(build: keyof typeof FOLDERS = "local"): Promise<Browser> {
  const folder = fileURLToPath(new URL(`../.output/${FOLDERS[build]}`, import.meta.url));
  const context = await chromium.launchPersistentContext("", {
    channel: "chromium",
    args: [
      // Lets a test click the toolbar icon through Chrome's debugging tools.
      "--enable-unsafe-extension-debugging",
      // Tests must never reach the live API or website.
      "--host-resolver-rules=MAP *.railway.app ~NOTFOUND",
      `--disable-extensions-except=${folder}`,
      `--load-extension=${folder}`,
    ],
  });
  const background = context.serviceWorkers()[0] ?? (await context.waitForEvent("serviceworker"));
  const panelUrl = `chrome-extension://${new URL(background.url()).host}/sidepanel.html`;
  return { context, background, panelUrl };
}

/** Click the real toolbar icon while this page is in front. */
export async function clickToolbarIcon({ context, background }: Browser, page: Page) {
  const cdp = await context.browser()!.newBrowserCDPSession();
  const { targetInfos } = await cdp.send("Target.getTargets", { filter: [{ type: "tab" }] });
  const tab = targetInfos.find((t) => t.url === page.url())!;
  const id = new URL(background.url()).host;
  await cdp.send("Extensions.triggerAction", { id, targetId: tab.targetId });
}
