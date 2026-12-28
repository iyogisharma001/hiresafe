import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { securityHeaders } from "../../security-headers";
import ErrorPage from "./error";
import NotFound from "./not-found";
import Privacy from "./privacy/page";

test("the error page offers a retry and never shows the technical error", async () => {
  const retry = vi.fn();
  render(<ErrorPage error={new Error("secret detail")} retry={retry} />);
  expect(screen.queryByText(/secret detail/)).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(retry).toHaveBeenCalledOnce();
});

test("the 404 page explains report links and leads back to the checker", () => {
  render(<NotFound />);
  expect(screen.getByText(/reports are deleted after 30 days/i)).toBeDefined();
  expect(screen.getByRole("link", { name: "Check an offer" }).getAttribute("href")).toBe("/");
});

test("the privacy page matches what the code does", () => {
  render(<Privacy />);
  const text = document.body.textContent ?? "";
  expect(text).toMatch(/No AI reads your message/);
  expect(text).toMatch(/deleted automatically 30 days/);
  expect(text).toMatch(/up to 6 more days/);
  expect(text).toMatch(/scrambled code made from your IP address/);
  expect(text).toMatch(/within 2 days/);
  expect(text).toMatch(/Railway/);
  expect(text).not.toMatch(/not switched on yet/);
});

test("the privacy page describes the Chrome extension", () => {
  render(<Privacy />);
  const text = document.body.textContent ?? "";
  expect(text).toMatch(/only after you click/);
  expect(text).toMatch(/not the address of the page/);
  expect(text).toMatch(/nothing is sent until you accept/);
  expect(text).toMatch(/until you close its panel or check something else/);
  expect(text).toMatch(/Limited Use requirements/);
});

function csp(apiUrl: string, development = false) {
  const headers = securityHeaders(apiUrl, development);
  return Object.fromEntries(headers.map((h) => [h.key, h.value]));
}

test("secure headers let the page talk only to itself and our API", () => {
  const headers = csp("https://api.hiresafe.example/path");
  const policy = headers["Content-Security-Policy"];
  expect(policy).toContain("connect-src 'self' https://api.hiresafe.example;");
  expect(policy).toContain("default-src 'self'");
  expect(policy).toContain("frame-ancestors 'none'");
  expect(policy).toContain("object-src 'none'");
  expect(policy).not.toContain("unsafe-eval");
  expect(headers["Strict-Transport-Security"]).toBe("max-age=31536000");
  expect(headers["Referrer-Policy"]).toBe("no-referrer");
  expect(headers["X-Frame-Options"]).toBe("DENY");
  expect(headers["X-Content-Type-Options"]).toBe("nosniff");
});

test("on this computer there is no HTTPS-only header", () => {
  expect(csp("http://localhost:8000")["Strict-Transport-Security"]).toBeUndefined();
});
