// The built extension in a real browser, against the local API.
// Playwright can't click Chrome's own right-click menu, so the click event is sent to the background
// script directly, and the panel page is opened in a tab. Test the real click and panel by hand.
import { fileURLToPath } from "node:url";
import {
  chromium,
  expect,
  test,
  type BrowserContext,
  type Page,
  type Worker,
} from "@playwright/test";
import type { browser } from "wxt/browser";

// Exists only inside the background script, where evaluate() runs its code.
declare const chrome: typeof browser;

const BUILD = fileURLToPath(new URL("../.output/chrome-mv3-dev", import.meta.url));
// The API's own address is the only one the extension may read without a real click.
const TEST_PAGE = "http://localhost:8000/fictional-offer";
const SCAM =
  "Congratulations! You are selected.\nPay Rs 1,999 registration fee to confirm.\nCall 9876543210.";

let context: BrowserContext;
let background: Worker;
let offer: Page;
let panel: Page;

test.beforeEach(async () => {
  context = await chromium.launchPersistentContext("", {
    channel: "chromium",
    args: [`--disable-extensions-except=${BUILD}`, `--load-extension=${BUILD}`],
  });
  background = context.serviceWorkers()[0] ?? (await context.waitForEvent("serviceworker"));
  await context.route(TEST_PAGE, (route) =>
    route.fulfill({ contentType: "text/html", body: "<div id=offer style='white-space:pre'></div>" }),
  );
  offer = await context.newPage();
  await offer.goto(TEST_PAGE);
  panel = await context.newPage();
  await panel.goto(`chrome-extension://${new URL(background.url()).host}/sidepanel.html`);
  await expect(panel.getByText("Check a job or internship message")).toBeVisible();
});

test.afterEach(() => context.close());

/** Select text on the page, then send what Chrome sends when the menu item is clicked. */
async function choose(text: string) {
  await offer.locator("#offer").evaluate((element, value) => {
    element.textContent = value;
    getSelection()!.selectAllChildren(element);
  }, text);
  await background.evaluate(
    async ([url, selectionText]) => {
      const tab = (await chrome.tabs.query({})).find((t) => t.url === url);
      const onClicked = chrome.contextMenus.onClicked as unknown as {
        dispatch: (info: object, tab: object | undefined) => void;
      };
      onClicked.dispatch({ menuItemId: "check-selection", frameId: 0, selectionText }, tab);
    },
    // Without line breaks, to prove that the page's own selection is used.
    [TEST_PAGE, text.replaceAll("\n", " ")],
  );
}

const accept = () => panel.getByRole("button", { name: "Check this text" }).click();

test("first use: nothing is sent before accepting, and later checks start straight away", async () => {
  const sent: string[] = [];
  // The answers are made up here, so this test uses none of the local API's hourly checks.
  await context.route("http://localhost:8000/v1/**", (route) => {
    sent.push(route.request().method());
    return route.fulfill({ status: 503, json: { error: { message: "Fictional answer." } } });
  });
  await choose(SCAM);
  await expect(panel.getByText("Nothing has been sent yet.")).toBeVisible();
  await panel.getByRole("button", { name: "Cancel" }).click();
  await expect(panel.getByText(/Nothing was sent/)).toBeVisible();

  await choose(SCAM);
  await expect(panel.getByText("Nothing has been sent yet.")).toBeVisible();
  await panel.waitForTimeout(1_000);
  expect(sent).toEqual([]);

  await accept();
  await expect(panel.getByRole("alert")).toContainText("Fictional answer.");
  expect(sent).toEqual(["POST"]);

  // Opened again, the panel remembers.
  await panel.reload();
  await expect(panel.getByText("Check a job or internship message")).toBeVisible();
  await choose(SCAM);
  await expect(panel.getByRole("alert")).toContainText("Fictional answer.");
  expect(sent).toEqual(["POST", "POST"]);
});

test("checks selected text with the real local API, then deletes it", async () => {
  const sent = panel.waitForRequest((r) => r.method() === "POST");
  await choose(SCAM);
  await accept();
  expect((await sent).postDataJSON()).toEqual({ text: SCAM });

  // The badge also holds the "!" icon.
  await expect(panel.locator(".badge")).toHaveText("!High risk", { timeout: 20_000 });
  const href = await panel.getByRole("link", { name: "Full report" }).getAttribute("href");
  expect(href).toMatch(/^http:\/\/localhost:3000\/report\/[0-9a-f-]{36}$/);

  const check = `http://localhost:8000/v1/checks/${href!.split("/").pop()}`;
  const saved = await (await context.request.get(check)).text();
  expect(saved).not.toContain("9876543210");

  await panel.getByRole("button", { name: "Delete this check" }).click();
  await panel.getByRole("button", { name: "Yes, delete" }).click();
  await expect(panel.getByText(/were deleted/)).toBeVisible();
  expect((await context.request.get(check)).status()).toBe(404);
});

test("too short and too long text is not sent", async () => {
  let requests = 0;
  panel.on("request", (r) => (requests += r.url().includes("/v1/") ? 1 : 0));
  await choose("Hi there");
  await expect(panel.getByRole("alert")).toContainText("too short");
  await choose("x".repeat(20_001));
  await expect(panel.getByRole("alert")).toContainText("too long");
  expect(requests).toBe(0);
});

test("rate limited: shows the API's message and waits for Retry-After", async () => {
  await panel.route("**/v1/checks", (route) =>
    route.fulfill({
      status: 429,
      headers: { "Retry-After": "120" },
      json: { error: { code: "rate_limited", message: "HireSafe has reached its daily limit." } },
    }),
  );
  await choose(SCAM);
  await accept();
  await expect(panel.getByRole("alert")).toContainText("HireSafe has reached its daily limit.");
  await expect(panel.getByText("You can try again in about 2 minutes.")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Try again" })).toBeDisabled();
});

test("offline: explains it and offers to try again", async () => {
  await panel.route("**/v1/checks", (route) => route.abort("internetdisconnected"));
  await choose(SCAM);
  await accept();
  await expect(panel.getByRole("alert")).toContainText("couldn't reach HireSafe");
  await expect(panel.getByRole("button", { name: "Try again" })).toBeEnabled();
});
