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

const CONFIRM =
  "Before I continue, please confirm in writing: is there any fee, deposit or paid training at any stage?";

test("payment warning is shown when the internship asks for money", () => {
  render(
    <ReportDetails report={makeReport({ payment_warning: "This internship asks you to pay Rs 2,999." })} />,
  );
  expect(screen.getByText("This internship asks you to pay Rs 2,999.")).toBeDefined();
});

test("no warning signs shows the late-payment note and the question to copy", () => {
  const note =
    "Some fake internships ask for money only at the last step. Check again if they mention any payment.";
  render(
    <ReportDetails
      report={makeReport({
        level: "not_enough_information",
        level_label: "Not enough information",
        reasons: [],
        follow_up_note: note,
        confirm_question: CONFIRM,
      })}
    />,
  );
  expect(screen.getByText(note)).toBeDefined();
  expect(screen.getByText(CONFIRM)).toBeDefined();
  expect(screen.getByRole("button", { name: "Copy question" })).toBeDefined();
});

test("medium reports show the question to copy", () => {
  render(
    <ReportDetails
      report={makeReport({ level: "medium", level_label: "Medium risk", confirm_question: CONFIRM })}
    />,
  );
  expect(screen.getByRole("button", { name: "Copy question" })).toBeDefined();
});

test("high reports do not show the question to copy", () => {
  render(<ReportDetails report={makeReport({ confirm_question: null })} />);
  expect(screen.queryByRole("button", { name: "Copy question" })).toBeNull();
});

test("evidence found only by the AI reading is labelled", () => {
  const quote = "you only need to cover Rs 1,200 for the course material.";
  const text = `The training is free; ${quote}`;
  render(
    <ReportDetails
      report={makeReport({
        level: "medium",
        level_label: "Medium risk",
        masked_text: text,
        reasons: [
          {
            rule_id: "POSSIBLE_PAYMENT",
            severity: "medium",
            points: 20,
            title: "This may ask you to pay. Check this line.",
            explanation: "Check the highlighted line.",
            evidence: [{ quote, start: text.indexOf(quote), end: text.length, source: "ai" }],
          },
        ],
      })}
    />,
  );
  expect(screen.getByText("This may ask you to pay. Check this line.")).toBeDefined();
  expect(screen.getByText(/found by the AI reading, not confirmed by the fixed rules/)).toBeDefined();
});

test("the no-fee-information note is shown once, even when it is also the summary", () => {
  const note = "This message doesn't say whether there's a fee. Ask before you register.";
  const { rerender } = render(
    <ReportDetails
      report={makeReport({
        level: "not_enough_information",
        level_label: "Not enough information",
        reasons: [],
        summary: note,
        fee_note: note,
      })}
    />,
  );
  expect(screen.getAllByText(note).length).toBe(1);
  rerender(
    <ReportDetails
      report={makeReport({ level: "not_enough_information", summary: "Other summary.", fee_note: note })}
    />,
  );
  expect(screen.getByText(note)).toBeDefined();
});

const BOND_NOTE =
  "This offer has a bond or repayment condition. Check the amount and duration before accepting.";

test("a bond note is shown under Good to know, apart from the warning signs", () => {
  const quote = "You must sign a service bond of 2 years.";
  const report = makeReport({
    level: "not_enough_information",
    level_label: "Not enough information",
    reasons: [],
    masked_text: quote,
    info_notes: [
      {
        rule_id: "BOND_OR_PENALTY",
        severity: "info",
        points: 0,
        title: BOND_NOTE,
        explanation: "",
        evidence: [{ quote, start: 0, end: quote.length, source: "pattern" }],
      },
    ],
  });
  const { container } = render(<ReportDetails report={report} />);
  expect(screen.getByRole("heading", { name: "Good to know" })).toBeDefined();
  expect(screen.getByText(BOND_NOTE)).toBeDefined();
  expect(screen.getByText(/add no points/)).toBeDefined();
  expect(screen.queryByRole("heading", { name: "Why" })).toBeNull();
  // A note is not a warning sign, so its line is not highlighted as a concern.
  expect(container.querySelectorAll("mark").length).toBe(0);
});

test("no Good to know section without notes", () => {
  render(<ReportDetails report={makeReport()} />);
  expect(screen.queryByRole("heading", { name: "Good to know" })).toBeNull();
});
