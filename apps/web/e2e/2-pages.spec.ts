import { API_URL, expect, expectGoodPage, test } from "./helpers";

for (const [path, heading] of [
  ["/how-it-works", "How HireSafe works"],
  ["/privacy", "Privacy"],
]) {
  test(`${path} fits a phone and is accessible`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    await expectGoodPage(page);
  });
}

test("the status page shows a live worker and a finished clean-up", async ({ page }) => {
  await page.goto("/status");
  await expect(page.getByText("Everything is working")).toBeVisible();
  await expect(page.getByText("Alive")).toBeVisible();
  await expect(page.getByText("Off: fixed rules only")).toBeVisible();
  await expectGoodPage(page);
});

test("an unknown address shows the 404 page", async ({ page }) => {
  const response = await page.goto("/no-such-page");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
  await expectGoodPage(page);
});

test("when the API is down, the student is told and keeps the pasted text", async ({ page }) => {
  await page.route(`${API_URL}/**`, (route) => route.abort());
  const text = "Pay Rs 999 registration fee to confirm your seat.";
  await page.goto("/");
  await page.getByLabel("Paste the offer message or email").fill(text);
  await page.getByRole("button", { name: "Check this offer" }).tap();
  await expect(page.getByText(/couldn't reach HireSafe/)).toBeVisible();
  await expect(page.getByLabel("Paste the offer message or email")).toHaveValue(text);
  await expectGoodPage(page);
});

test("secure headers are sent by the website and the API", async ({ request }) => {
  const web = (await request.get("/")).headers();
  expect(web["content-security-policy"]).toContain(`connect-src 'self' ${API_URL};`);
  expect(web["x-powered-by"]).toBeUndefined();
  const api = (await request.get(`${API_URL}/health`)).headers();
  for (const headers of [web, api]) {
    expect(headers["content-security-policy"]).toContain("frame-ancestors 'none'");
    expect(headers["x-frame-options"]).toBe("DENY");
    expect(headers["referrer-policy"]).toBe("no-referrer");
    expect(headers["x-content-type-options"]).toBe("nosniff");
  }
  expect(api["strict-transport-security"]).toBeDefined();
  expect((await request.get(`${API_URL}/docs`)).status()).toBe(404);
});
