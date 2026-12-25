import { API_URL, expect, expectGoodPage, test } from "./helpers";

// Must run last: it uses up this computer's checks for the hour.
test("fake IP headers don't avoid the limit, and a blocked student sees when to return", async ({
  page,
  request,
}) => {
  const statuses: number[] = [];
  for (let i = 1; i <= 21 && statuses.at(-1) !== 429; i++) {
    const fake = `198.51.100.${i}`;
    const response = await request.post(`${API_URL}/v1/checks`, {
      data: { text: "Pay Rs 999 registration fee to confirm your seat." },
      headers: { "X-Real-IP": fake, "X-Forwarded-For": fake, Forwarded: `for=${fake}` },
    });
    statuses.push(response.status());
  }
  expect(statuses.at(-1)).toBe(429);
  expect(statuses.slice(0, -1).every((status) => status === 202)).toBe(true);

  await page.goto("/");
  await page.getByRole("button", { name: /Scam asking for a fee/ }).tap();
  await page.getByRole("button", { name: "Check this offer" }).tap();
  await expect(
    page.getByText(/You can try again after \d{1,2}:\d\d (AM|PM) on \d{1,2} \w+ \(India time\)/),
  ).toBeVisible();
  await expectGoodPage(page);
});
