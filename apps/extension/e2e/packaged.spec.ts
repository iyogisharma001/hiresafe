// The production build, exactly as packaged. Every answer is made up, and launch() blocks the live
// address, so nothing in this file can reach the live API.
import { expect, test } from "@playwright/test";
import { ID, makeCheck } from "../test/fixtures";
import { clickToolbarIcon, launch, type Browser } from "./launch";

const API = "https://api-production-af28ec72.up.railway.app";
const SITE = "https://web-production-e2b94059.up.railway.app";
const OFFER = "Fictional offer. Pay Rs 1,999 registration fee to confirm your seat.";

let opened: Browser;
test.beforeEach(async () => {
  opened = await launch("production");
});
test.afterEach(() => opened.context.close());

test("tests can't reach the live API", async () => {
  const panel = await opened.context.newPage();
  await panel.goto(opened.panelUrl);
  const answer = await panel.evaluate(
    (url) => fetch(url).then(() => "reached", () => "blocked"),
    `${API}/health`,
  );
  expect(answer).toBe("blocked");
});

test("the packaged build checks a page and uses only the live addresses", async () => {
  const { context, panelUrl } = opened;
  const requests: string[] = [];
  await context.route(/railway\.app/, (route) => {
    const request = route.request();
    requests.push(`${request.method()} ${request.url()}`);
    return request.method() === "POST"
      ? route.fulfill({ status: 202, json: { id: ID, status: "queued", deletion_token: "x" } })
      : route.fulfill({ json: makeCheck() });
  });
  await context.route("http://offer.test/", (route) =>
    route.fulfill({ contentType: "text/html", body: `<p>${OFFER}</p>` }),
  );
  const page = await context.newPage();
  await page.goto("http://offer.test/");
  const panel = await context.newPage();
  const others: string[] = [];
  panel.on("request", (r) => {
    if (r.url().startsWith("http") && !r.url().startsWith(API)) others.push(r.url());
  });
  await panel.goto(panelUrl);
  await page.bringToFront();

  await clickToolbarIcon(opened, page);
  await panel.getByRole("button", { name: "Check this page" }).click();
  await expect(panel.getByRole("textbox")).toHaveValue(OFFER);
  expect(requests).toEqual([]);
  await panel.getByRole("button", { name: "Check this text" }).click();
  await expect(panel.locator(".badge")).toHaveText("!High risk");
  expect(requests).toEqual([`POST ${API}/v1/checks`, `GET ${API}/v1/checks/${ID}`]);
  expect(others).toEqual([]);
  await expect(panel.getByRole("link", { name: "Full report" })).toHaveAttribute(
    "href",
    `${SITE}/report/${ID}`,
  );
});
