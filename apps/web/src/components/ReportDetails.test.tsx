import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { makeReport } from "@/test/fixtures";
import { ReportDetails } from "./ReportDetails";

test("shows level as text with an icon, summary, evidence and next steps", () => {
  const { container } = render(<ReportDetails report={makeReport()} />);
  const badge = container.querySelector("[data-level='high']");
  expect(badge?.textContent).toContain("High risk");
  expect(badge?.querySelector("[aria-hidden='true']")).not.toBeNull();
  expect(screen.getByText(/asks you to pay Rs 2,999 before joining/)).toBeDefined();
  expect(screen.getAllByText("Pay Rs 2,999 registration fee for your laptop.").length).toBeGreaterThan(0);
  expect(screen.getByText(/1930/)).toBeDefined();
  expect(screen.getByText("Domain was registered very recently:")).toBeDefined();
});

test("offer text is rendered as text, never as HTML", () => {
  const { container } = render(<ReportDetails report={makeReport()} />);
  expect(container.querySelector("img")).toBeNull();
  expect(container.textContent).toContain("<img src=x onerror=alert(1)>");
});

test("highlights evidence in the checked message", () => {
  const { container } = render(<ReportDetails report={makeReport()} />);
  const marks = Array.from(container.querySelectorAll("mark")).map((m) => m.textContent);
  expect(marks).toContain("Pay Rs 2,999 registration fee for your laptop.");
});

test("partial results say the report uses rules only", () => {
  render(<ReportDetails report={makeReport({ partial: true, analysis_mode: "rules_only" })} />);
  expect(screen.getByText(/Partial result/)).toBeDefined();
});

test("no warning signs keeps the cautious wording", () => {
  const summary =
    "We found no warning signs in this text, but we couldn't verify the company. Check its official website before sharing documents.";
  const { container } = render(
    <ReportDetails
      report={makeReport({
        level: "not_enough_information",
        level_label: "Not enough information",
        summary,
        reasons: [],
      })}
    />,
  );
  expect(container.querySelector("[data-level='not_enough_information']")?.textContent).toContain(
    "Not enough information",
  );
  expect(screen.getByText(summary)).toBeDefined();
  expect(screen.queryByRole("heading", { name: "Why" })).toBeNull();
});

test("the fake reader is never described as AI", () => {
  render(<ReportDetails report={makeReport()} />);
  expect(screen.getByText(/built-in test reader \(no AI yet\)/)).toBeDefined();
});
