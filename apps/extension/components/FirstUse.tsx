type Props = { text: string; onAccept: () => void; onCancel: () => void };

/** Shown before the first check. Nothing is sent until the student accepts. */
export function FirstUse({ text, onAccept, onCancel }: Props) {
  return (
    <section aria-labelledby="first-use-heading">
      <h2 id="first-use-heading">Before your first check</h2>
      <p role="status">Nothing has been sent yet.</p>
      <ul>
        <li>This text will be sent to HireSafe.</li>
        <li>
          Personal details are masked before it is saved. Masking is best effort and can miss some.
        </li>
        <li>The report is deleted after 30 days.</li>
      </ul>
      {/* Focusable, so a long text can be scrolled with the keyboard. */}
      <div className="card full-text" role="region" aria-label="Text to check" tabIndex={0}>
        {text}
      </div>
      <div className="buttons">
        <button type="button" onClick={onAccept}>
          Check this text
        </button>
        <button type="button" className="secondary" onClick={onCancel}>
          Cancel
        </button>
      </div>
      <p className="small">After you accept once, later checks start straight away.</p>
    </section>
  );
}
