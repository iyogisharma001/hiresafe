import { checkOffer, expect, expectGoodPage, expectLevel, test } from "./helpers";

// Made-up messages.
const CLEAN =
  "Following your interview on 3 December, Nimbus Analytics is glad to offer you a data analyst " +
  "internship. Stipend is Rs 15,000 per month. Bring your documents on joining day.";

test("a scam offer: report, feedback, then delete", async ({ page }) => {
  await page.goto("/");
  await expectGoodPage(page);
  await page.getByRole("button", { name: /Scam asking for a fee/ }).tap();
  await page.getByRole("button", { name: "Check this offer" }).tap();
  await page.waitForURL(/\/report\//);
  await expectLevel(page, "high", "High risk");
  await expect(page.getByText(/This internship asks you to pay/).first()).toBeVisible();
  await expectGoodPage(page);

  await page.getByLabel("Looks right").check();
  await page.getByLabel(/Comment/).fill("Helpful");
  await page.getByRole("button", { name: "Send feedback" }).tap();
  await expect(page.getByText(/Thanks\. Your feedback/)).toBeVisible();

  const report = page.url();
  page.on("dialog", (dialog) => void dialog.accept());
  await page.getByRole("button", { name: "Delete this check" }).tap();
  await expect(page.getByLabel("Paste the offer message or email")).toBeVisible();
  await page.goto(report);
  await expect(page.getByText("Check not found")).toBeVisible();
  await expectGoodPage(page);
});

test("a clean offer: cautious wording, question and link can be copied", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await checkOffer(page, CLEAN);
  await expectLevel(page, "not_enough_information", "Not enough information");
  await expect(page.getByText(/couldn't verify the company/).first()).toBeVisible();
  const clipboard = () => page.evaluate(() => navigator.clipboard.readText());
  await page.getByRole("button", { name: "Copy question" }).tap();
  await expect(page.getByText(/^Copied\./)).toBeVisible();
  expect(await clipboard()).toContain("is there any fee, deposit or paid training");
  await page.getByRole("button", { name: "Copy report link" }).tap();
  await expect(page.getByText("Link copied.")).toBeVisible();
  expect(await clipboard()).toBe(page.url());
  await expectGoodPage(page);
});

test("a very long word does not break the phone layout", async ({ page }) => {
  await checkOffer(page, `Pay Rs 999 registration fee at https://example.com/${"a".repeat(300)}`);
  await expectLevel(page, "high", "High risk");
  await expectGoodPage(page);
});

test("a text that is too short explains what to do", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Paste the offer message or email").fill("hello");
  await page.getByRole("button", { name: "Check this offer" }).tap();
  await expect(page.getByText(/Paste the full offer message/)).toBeVisible();
  await expectGoodPage(page);
});
