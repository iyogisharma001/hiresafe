// "Check this page" in a real browser, with made-up pages. The toolbar icon click is real, so Chrome
// itself decides which pages may be read. The panel is opened in a background tab.
import { expect, test, type BrowserContext, type Page, type Worker } from "@playwright/test";
import type { browser } from "wxt/browser";
import { makeReport } from "../test/fixtures";
import { clickToolbarIcon, launch, type Browser } from "./launch";

// Exists only inside the background script, where evaluate() runs its code.
declare const chrome: typeof browser;

const ONE = "http://one.test/offer";
const OFFER = "Fictional offer from page one. Pay Rs 1,999 registration fee to confirm.";
const OTHER = "Fictional offer from page two. Interview on Monday, no fee is charged.";
const FORM = `
  <p>${OFFER}</p>
  <form>
    <input type="password" value="SECRET-password"><input value="SECRET-input">
    <textarea>SECRET-area</textarea><select><option selected>SECRET-option</option></select>
    <div contenteditable>SECRET-editable</div><div role="textbox">SECRET-role</div>
  </form>
  <p hidden>SECRET-hidden</p>`;
// Like a news site: a long menu with one word per line, before the offer.
const MENU = Array.from({ length: 80 }, (_, i) => `Menu ${i + 1}`);
const PAGES: Record<string, string> = {
  "/offer": `<p>${OFFER}</p>`,
  "/other": `<p>${OTHER}</p>`,
  "/news": `<ul>${MENU.map((word) => `<li>${word}</li>`).join("")}</ul><p>${OFFER}</p>`,
  "/form": FORM,
  "/empty": "<input value='SECRET-input'>",
  "/long": `<p>${OFFER}</p><p>${"More details. ".repeat(1_500)}</p>`,
  "/huge": `<p>${"More details. ".repeat(10_000)}</p>`,
};

let opened: Browser;
let context: BrowserContext;
let background: Worker;
let page: Page;
let panel: Page;
let sent: string[];

test.beforeEach(async () => {
  opened = await launch();
  ({ context, background } = opened);
  await context.route(/^http:\/\/(one|two)\.test\//, (route) =>
    route.fulfill({
      contentType: "text/html",
      body: PAGES[new URL(route.request().url()).pathname] ?? "",
    }),
  );
  page = await context.newPage();
  await page.goto(ONE);
  panel = await context.newPage();
  sent = [];
  panel.on("request", (r) => {
    if (r.method() === "POST") sent.push(r.postDataJSON().text);
  });
  await panel.goto(opened.panelUrl);
  await page.bringToFront();
});

test.afterEach(() => context.close());

const clickIcon = () => clickToolbarIcon(opened, page);
const checkPage = () => panel.getByRole("button", { name: "Check this page" }).click();
const box = () => panel.getByRole("textbox", { name: /^Text from/ });
const confirm = () => panel.getByRole("button", { name: "Check this text" });

test("without access it asks for the icon click, and then works", async () => {
  await checkPage();
  await expect(panel.getByRole("alert")).toContainText(
    "Click the HireSafe icon in Chrome's toolbar, then try again.",
  );
  await clickIcon();
  await panel.getByRole("button", { name: "Try again" }).click();
  await expect(box()).toHaveValue(OFFER);
  expect(sent).toEqual([]);
});

test("checks the edited text with the real local API, only after confirming", async () => {
  await clickIcon();
  await checkPage();
  await expect(panel.getByText("Nothing has been sent yet.")).toBeVisible();
  await box().fill(`${OFFER} Edited.`);
  await panel.waitForTimeout(500);
  expect(sent).toEqual([]);
  await confirm().click();
  await expect(panel.locator(".badge")).toHaveText("!High risk", { timeout: 20_000 });
  expect(sent).toEqual([`${OFFER} Edited.`]);

  // The result stays. It is marked while the student is in another tab, and not once they are back.
  const note = panel.getByRole("note");
  await expect(note).toHaveCount(0);
  const otherTab = await context.newPage();
  await otherTab.bringToFront();
  await expect(note).toContainText("This is about the earlier page.");
  await page.bringToFront();
  await expect(note).toHaveCount(0);

  // A reloaded page may say something else, so the note stays, also after switching tabs.
  await page.reload();
  await expect(note).toContainText("This is about the earlier page.");
  await otherTab.bringToFront();
  await page.bringToFront();
  await panel.waitForTimeout(500);
  await expect(note).toBeVisible();
  await panel.getByRole("button", { name: "Delete this check" }).click();
  await panel.getByRole("button", { name: "Yes, delete" }).click();
  await expect(panel.getByText(/were deleted/)).toBeVisible();
});

test("on a page with a long menu, the result is in sight without scrolling", async () => {
  // About the smallest side panel on a small laptop.
  await panel.setViewportSize({ width: 360, height: 500 });
  // A made-up answer, so this test uses none of the local API's hourly checks.
  const id = "6f1c2d3e-0000-4000-8000-000000000000";
  await panel.route("**/v1/checks", (route) =>
    route.fulfill({ status: 202, json: { id, status: "queued", deletion_token: "x" } }),
  );
  await panel.route("**/v1/checks/*", (route) =>
    route.fulfill({ json: { id, status: "complete", report: makeReport() } }),
  );
  await page.goto("http://one.test/news");
  await clickIcon();
  await checkPage();
  const text = await box().inputValue();
  expect(text.split("\n").length).toBeGreaterThan(80);
  await confirm().click();

  await expect(panel.locator(".badge")).toBeInViewport({ ratio: 1 });
  await expect(panel.locator("[aria-live=polite]")).toContainText("Result: High risk.");
  const excerpt = panel.locator(".checked-text p");
  await expect(excerpt).toContainText("Menu 1 Menu 2 Menu 3");
  const lines = await excerpt.evaluate(
    (p) => p.clientHeight / Number.parseFloat(getComputedStyle(p).lineHeight),
  );
  expect(Math.round(lines)).toBe(3);
  expect(sent).toEqual([text]);

  // The panel still works after a result: check the page once more.
  await checkPage();
  await expect(box()).toHaveValue(text);
});

test("the right-click item shows the same preview", async () => {
  // Playwright can't click Chrome's menu. The icon gives the access that the real click would give.
  await clickIcon();
  await background.evaluate(async () => {
    const [tab] = await chrome.tabs.query({ active: true });
    const onClicked = chrome.contextMenus.onClicked as unknown as {
      dispatch: (info: object, tab: object | undefined) => void;
    };
    onClicked.dispatch({ menuItemId: "check-page", frameId: 0 }, tab);
  });
  await expect(box()).toHaveValue(OFFER);
  await panel.getByRole("button", { name: "Cancel" }).click();
  await expect(panel.getByText(/Nothing was sent/)).toBeVisible();
  expect(sent).toEqual([]);
});

test("never reads password boxes, other form fields or hidden text", async () => {
  await page.goto("http://one.test/form");
  await clickIcon();
  await checkPage();
  await expect(box()).toHaveValue(OFFER);
});

for (const [name, move] of [
  ["another page on the same site", () => page.goto("http://one.test/other")],
  ["a different site", () => page.goto("http://two.test/other")],
  ["a new address without a page load", () => page.evaluate(() => history.pushState({}, "", "#2"))],
  [
    "another tab",
    async () => {
      const tab = await context.newPage();
      await tab.goto("http://two.test/other");
      await tab.bringToFront();
    },
  ],
] as [string, () => Promise<unknown>][]) {
  test(`moving to ${name} removes the old text`, async () => {
    await clickIcon();
    await checkPage();
    await expect(box()).toHaveValue(OFFER);
    await move();
    await expect(panel.getByRole("alert")).toContainText("You moved to another page");
    await expect(box()).toHaveCount(0);
    await expect(panel.getByText(OFFER)).toHaveCount(0);
    expect(sent).toEqual([]);
  });
}

test("empty, long and huge pages get clear messages", async () => {
  await page.goto("http://one.test/empty");
  await clickIcon();
  await checkPage();
  await expect(panel.getByRole("alert")).toContainText("We found no text to read on this page");

  await page.goto("http://one.test/long");
  await panel.getByRole("button", { name: "Try again" }).click();
  await expect(panel.getByRole("alert")).toContainText("too long to check");
  await expect(confirm()).toBeDisabled();
  await box().fill(OFFER);
  await expect(confirm()).toBeEnabled();
  await panel.getByRole("button", { name: "Cancel" }).click();

  await page.goto("http://one.test/huge");
  await checkPage();
  await expect(panel.getByRole("alert")).toContainText("too much text to show here");
  expect(sent).toEqual([]);
});

test("Chrome's own pages can't be read, even after an icon click", async () => {
  await page.goto("chrome://version");
  await clickIcon();
  await checkPage();
  const alert = panel.getByRole("alert");
  await expect(alert).toContainText("We couldn't read this page");
  await expect(alert).toContainText(/Chrome doesn['’]t let extensions read this page/);
  expect(sent).toEqual([]);
});
