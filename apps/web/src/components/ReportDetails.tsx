import type { Report } from "@/lib/api/client";
import { highlight } from "@/lib/highlight";
import { CopyQuestion } from "./CopyQuestion";
import { RiskBadge } from "./RiskBadge";

const MODE_LABELS: Record<Report["analysis_mode"], string> = {
  ai_and_rules: "Facts read by AI; risk level set by rules.",
  test_reader_and_rules: "Facts read by a built-in test reader (no AI yet); risk level set by rules.",
  rules_only: "Rules only.",
};

export function ReportDetails({ report }: { report: Report }) {
  const ranges = report.reasons.flatMap((r) => r.evidence);
  const pieces = highlight(report.masked_text, ranges);
  const extracted = report.extracted;
  const facts = [
    ["Company", extracted.company],
    ["Role", extracted.role],
    ["Pay", extracted.salary],
    ["Sender's email domain", extracted.sender_domain],
  ].filter((pair): pair is [string, string] => Boolean(pair[1]));

  return (
    <article className="flex flex-col gap-6">
      <section aria-labelledby="result-heading" className="flex flex-col gap-3">
        <h2 id="result-heading" className="sr-only">
          Result
        </h2>
        <RiskBadge level={report.level} label={report.level_label} />
        {report.payment_warning && (
          <p className="rounded border-2 border-red-700 bg-red-50 p-3 text-lg font-semibold text-red-900">
            {report.payment_warning}
          </p>
        )}
        <p className="text-lg">{report.summary}</p>
        {report.fee_note && report.fee_note !== report.summary && (
          <p className="font-medium">{report.fee_note}</p>
        )}
        {report.follow_up_note && <p>{report.follow_up_note}</p>}
        {report.partial && (
          <p className="rounded border border-slate-400 bg-slate-100 p-3 text-sm">
            Partial result: the AI step didn&apos;t work for this check, so this report uses
            rules only.
          </p>
        )}
      </section>

      {report.confirm_question && <CopyQuestion question={report.confirm_question} />}

      {report.reasons.length > 0 && (
        <section aria-labelledby="reasons-heading">
          <h2 id="reasons-heading" className="mb-2 text-xl font-semibold">
            Why
          </h2>
          <ul className="flex flex-col gap-3">
            {report.reasons.map((reason) => (
              <li key={reason.rule_id} className="rounded border border-slate-300 bg-white p-3">
                <p className="font-semibold">
                  {reason.title}{" "}
                  <span className="text-sm font-normal text-muted">({reason.severity})</span>
                </p>
                <p className="text-sm">{reason.explanation}</p>
                <ul className="mt-2 flex flex-col gap-1">
                  {reason.evidence.map((ev) => (
                    <li key={`${ev.start}-${ev.end}`} className="text-sm">
                      <span className="sr-only">Quoted from the message: </span>
                      <q className="bg-yellow-100">{ev.quote}</q>
                      {ev.source === "ai" && (
                        <span className="ml-1 text-muted">
                          (found by the AI reading, not confirmed by the fixed rules)
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        </section>
      )}

      {report.info_notes.length > 0 && (
        <section aria-labelledby="notes-heading">
          <h2 id="notes-heading" className="mb-2 text-xl font-semibold">
            Good to know
          </h2>
          <p className="mb-2 text-sm text-muted">
            These are not warning signs and add no points to the risk level.
          </p>
          <ul className="flex flex-col gap-3">
            {report.info_notes.map((note) => (
              <li key={note.rule_id} className="rounded border border-slate-300 bg-white p-3">
                <p className="font-semibold">{note.title}</p>
                <ul className="mt-2 flex flex-col gap-1">
                  {note.evidence.map((ev) => (
                    <li key={`${ev.start}-${ev.end}`} className="text-sm">
                      <span className="sr-only">Quoted from the message: </span>
                      <q>{ev.quote}</q>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="steps-heading">
        <h2 id="steps-heading" className="mb-2 text-xl font-semibold">
          What to do next
        </h2>
        <ul className="list-disc pl-5">
          {report.next_steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="text-heading">
        <h2 id="text-heading" className="mb-2 text-xl font-semibold">
          The message we checked
        </h2>
        <p className="mb-2 text-sm text-muted">
          Highlighted parts are the lines that caused concern. Personal details are hidden.
        </p>
        <p className="whitespace-pre-wrap rounded border border-slate-300 bg-white p-3">
          {pieces.map((piece, i) =>
            piece.highlighted ? (
              <mark key={i} className="bg-yellow-100">
                {piece.text}
              </mark>
            ) : (
              <span key={i}>{piece.text}</span>
            ),
          )}
        </p>
      </section>

      {facts.length > 0 && (
        <section aria-labelledby="facts-heading">
          <h2 id="facts-heading" className="mb-2 text-xl font-semibold">
            What the message says
          </h2>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
            {facts.map(([label, value]) => (
              <div key={label} className="contents">
                <dt className="font-medium">{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      <section aria-labelledby="checked-heading">
        <h2 id="checked-heading" className="mb-2 text-xl font-semibold">
          What we checked
        </h2>
        <ul className="list-disc pl-5">
          {report.checked.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="unverified-heading">
        <h2 id="unverified-heading" className="mb-2 text-xl font-semibold">
          What we couldn&apos;t verify
        </h2>
        <ul className="list-disc pl-5">
          {report.could_not_verify.map((item) => (
            <li key={item.title}>
              <span className="font-medium">{item.title}:</span> {item.reason}
            </li>
          ))}
        </ul>
      </section>

      <footer className="flex flex-col gap-2 text-sm text-muted">
        <p>{report.disclaimer}</p>
        <p>{report.masking_note}</p>
        <p>
          Ruleset {report.ruleset_version}.{" "}
          {MODE_LABELS[report.analysis_mode]}
        </p>
      </footer>
    </article>
  );
}
