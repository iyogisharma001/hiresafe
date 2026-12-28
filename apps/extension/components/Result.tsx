import { useEffect, useRef, useState } from "react";
import { addressesFor, reportUrl } from "../lib/config";
import type { Report } from "../lib/shared";
import type { View } from "../lib/session";

// An icon and words as well as colour, so nobody has to rely on colour alone.
const ICONS: Record<Report["level"], string> = {
  high: "!",
  medium: "!",
  low: "✓",
  not_enough_information: "?",
};

type Props = { view: Extract<View, { kind: "result" }>; onDelete: () => void };

/** A short version of the report. Everything is plain text, never HTML. */
export function Result({ view, onDelete }: Props) {
  const { report } = view;
  const badge = useRef<HTMLParagraphElement>(null);

  // Runs once, when the result arrives. Does nothing if the risk level is already in sight.
  // Braces matter: Chrome returns a promise here, and React would take it for a clean-up function.
  useEffect(() => {
    badge.current?.scrollIntoView({ block: "nearest" });
  }, []);

  const link = reportUrl(addressesFor(import.meta.env.MODE).site, view.id);
  return (
    <article>
      <section>
        <p ref={badge} className={`badge ${report.level}`}>
          <span aria-hidden="true">{ICONS[report.level]}</span>
          {report.level_label}
        </p>
        {report.payment_warning && <p className="card warning">{report.payment_warning}</p>}
        <p>{report.summary}</p>
        {report.fee_note && report.fee_note !== report.summary && <p>{report.fee_note}</p>}
        {report.follow_up_note && <p>{report.follow_up_note}</p>}
        {report.partial && (
          <p className="small">Partial result: one step didn&apos;t work, so this uses rules only.</p>
        )}
      </section>

      <p>
        <a className="button" href={link} target="_blank" rel="noopener noreferrer">
          Full report
        </a>
      </p>

      <Reasons title="Why" items={report.reasons} />
      <Reasons title="Good to know" items={report.info_notes ?? []} />

      {report.confirm_question && (
        <section>
          <h2>Ask the recruiter</h2>
          <p className="card">{report.confirm_question}</p>
        </section>
      )}

      <section>
        <h2>What to do next</h2>
        <ul>
          {report.next_steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ul>
      </section>

      <DeleteCheck busy={view.deleting} error={view.deleteError} onDelete={onDelete} />
      <p className="small">{report.disclaimer}</p>
    </article>
  );
}

function Reasons({ title, items }: { title: string; items: Report["reasons"] }) {
  if (items.length === 0) return null;
  return (
    <section>
      <h2>{title}</h2>
      <ul className="reasons">
        {items.map((item) => (
          <li key={item.rule_id} className="card">
            <p>
              <b>{item.title}</b>
            </p>
            <p>{item.explanation}</p>
            {item.evidence.map((ev) => (
              <p key={`${ev.start}-${ev.end}`}>
                <q>{ev.quote}</q>
              </p>
            ))}
          </li>
        ))}
      </ul>
    </section>
  );
}

function DeleteCheck(props: { busy: boolean; error: string | null; onDelete: () => void }) {
  const [asking, setAsking] = useState(false);
  return (
    <section>
      {asking ? (
        <>
          <p>Delete this check and its report? This can&apos;t be undone.</p>
          <div className="buttons">
            <button type="button" className="danger" disabled={props.busy} onClick={props.onDelete}>
              {props.busy ? "Deleting…" : "Yes, delete"}
            </button>
            <button
              type="button"
              className="secondary"
              disabled={props.busy}
              onClick={() => setAsking(false)}
            >
              Keep it
            </button>
          </div>
        </>
      ) : (
        <div className="buttons">
          <button type="button" className="danger" onClick={() => setAsking(true)}>
            Delete this check
          </button>
        </div>
      )}
      {props.error && <p role="alert">{props.error}</p>}
      <p className="small">
        You can delete it here until you close this panel or check something else. After that, it is
        deleted automatically 30 days after the check.
      </p>
    </section>
  );
}
