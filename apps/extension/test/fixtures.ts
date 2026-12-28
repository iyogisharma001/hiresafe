// Fictional offers and reports for tests.
import type { CheckResponse, Report } from "../lib/shared";

export const OFFER = "Dear candidate, pay Rs 2,999 registration fee today.";
export const OTHER_OFFER = "Interview on Monday at our office. No fee is charged.";
export const ID = "6f1c2d3e-0000-4000-8000-000000000000";

export function makeReport(overrides: Partial<Report> = {}): Report {
  return {
    level: "high",
    level_label: "High risk",
    summary: "High risk: asks you to pay Rs 2,999 before joining.",
    points: 100,
    ruleset_version: "test",
    language: "en",
    partial: false,
    analysis_mode: "rules_only",
    reasons: [
      {
        rule_id: "PAY_BEFORE_JOIN",
        severity: "critical",
        points: 100,
        title: "Asks you to pay money",
        explanation: "Genuine employers do not charge fees.",
        evidence: [
          { quote: "<img src=x onerror=alert(1)>", source: "pattern", start: 0, end: 28 },
        ],
      },
    ],
    info_notes: [],
    checked: ["Requests for money"],
    could_not_verify: [],
    next_steps: ["Do not pay any money."],
    extracted: { fees_requested: [], documents_requested: [], deadlines: [] },
    masked_text: OFFER,
    masking_note: "Masking is best effort.",
    disclaimer: "This is guidance and can be wrong.",
    ...overrides,
  };
}

export function makeCheck(overrides: Partial<CheckResponse> = {}): CheckResponse {
  return {
    id: ID,
    status: "complete",
    created_at: "2026-12-27T10:00:00Z",
    expires_at: "2027-01-26T10:00:00Z",
    report: makeReport(),
    error_code: null,
    ...overrides,
  };
}

export function json(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), { status, headers });
}

export function created(id = ID): Response {
  return json({ id, status: "queued", deletion_token: `token-${id}` }, 202);
}
