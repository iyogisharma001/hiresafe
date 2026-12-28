import { expect, test } from "vitest";
import { addressesFor, reportUrl } from "./config";

const ID = "6f1c2d3e-0000-4000-8000-000000000000";

test("the full report link is right for the local website", () => {
  expect(reportUrl(addressesFor("development").site, ID)).toBe(`http://localhost:3000/report/${ID}`);
});

test("the full report link is right for the live website", () => {
  expect(reportUrl(addressesFor("production").site, ID)).toBe(
    `https://web-production-e2b94059.up.railway.app/report/${ID}`,
  );
});

test("an unexpected id can't change where the link goes", () => {
  expect(reportUrl("https://site.example", "../x?y")).toBe("https://site.example/report/..%2Fx%3Fy");
});

test("only a production build uses the live API", () => {
  expect(addressesFor("production").api).toMatch(/^https:/);
  expect(addressesFor("development").api).toBe("http://localhost:8000");
  expect(addressesFor("test").api).toBe("http://localhost:8000");
});
