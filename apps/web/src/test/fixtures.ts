import type { CheckResponse, Report } from "@/lib/api/client";

const TEXT =
  "Pay Rs 2,999 registration fee for your laptop. Reply within 2 hours. <img src=x onerror=alert(1)>";

const PAY = "Pay Rs 2,999 registration fee for your laptop.";
const HTML = "<img src=x onerror=alert(1)>";
const at = (quote: string) => ({
  quote,
  start: TEXT.indexOf(quote),
  end: TEXT.indexOf(quote) + quote.length,
  source: "pattern" as const,
});

export function makeReport(overrides: Partial<Report> = {}): Report {
  return {
    level: "high",
    level_label: "High risk",
    summary: "High risk: asks you to pay Rs 2,999 before joining, and 1 more warning sign.",
    points: 108,
    ruleset_version: "2026.12-campus1",
    language: "en",
    partial: false,
    analysis_mode: "test_reader_and_rules",
    reasons: [
      {
        rule_id: "PAY_BEFORE_JOIN",
        severity: "critical",
        points: 100,
        title: "Asks you to pay money",
        explanation: "Genuine employers do not charge fees.",
        evidence: [at(PAY)],
      },
      {
        rule_id: "PRESSURE",
        severity: "low",
        points: 8,
        title: "Pushes you to act very quickly",
        explanation: "Short deadlines stop you checking.",
        evidence: [at(HTML)],
      },
    ],
    info_notes: [],
    checked: ["Requests for money"],
    could_not_verify: [
      { rule_id: "NEW_DOMAIN", title: "Domain was registered very recently", reason: "Not yet." },
    ],
    next_steps: [
      "Do not pay any money.",
      "If you have already lost money, call the cybercrime helpline 1930 or report at https://cybercrime.gov.in.",
    ],
    extracted: {
      company: "MegaMart India",
      role: null,
      salary: null,
      sender_domain: "gmail.com",
      fees_requested: [],
      documents_requested: [],
      deadlines: [],
    },
    masked_text: TEXT,
    masking_note: "Masking is best effort.",
    disclaimer: "This is guidance and can be wrong.",
    ...overrides,
  };
}

export function makeCheck(overrides: Partial<CheckResponse> = {}): CheckResponse {
  return {
    id: "6f1c2d3e-0000-4000-8000-000000000000",
    status: "complete",
    created_at: "2026-12-15T10:00:00Z",
    expires_at: "2027-01-14T10:00:00Z",
    report: makeReport(),
    error_code: null,
    ...overrides,
  };
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}
