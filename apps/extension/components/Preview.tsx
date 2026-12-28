import { useState } from "react";
import { MAX_CHARS, MIN_CHARS, countCharacters } from "../lib/session";

type Props = { text: string; host: string; onConfirm: (text: string) => void; onCancel: () => void };

const number = (value: number) => value.toLocaleString("en-IN");

/** The text of a page, which can be edited. Exactly what is in the box is sent, after a click. */
export function Preview({ text: pageText, host, onConfirm, onCancel }: Props) {
  const [text, setText] = useState(pageText);
  const length = countCharacters(text.trim());
  const tooLong = length > MAX_CHARS;
  const tooShort = length < MIN_CHARS;
  return (
    <section aria-labelledby="preview-heading">
      <h2 id="preview-heading">Look at the text before you send it</h2>
      <p role="status">Nothing has been sent yet.</p>
      <ul>
        <li>Delete anything that isn&apos;t part of the offer, such as other people&apos;s messages.</li>
        <li>Only the text in this box will be sent to HireSafe.</li>
        <li>
          Personal details are masked before it is saved. Masking is best effort and can miss some.
        </li>
        <li>The report is deleted after 30 days.</li>
      </ul>
      <label htmlFor="page-text">Text from {host || "this page"}</label>
      <textarea
        id="page-text"
        rows={12}
        value={text}
        onChange={(event) => setText(event.target.value)}
        aria-describedby="page-text-count"
        aria-invalid={tooLong || tooShort}
      />
      <p id="page-text-count" className="small">
        {number(length)} of {number(MAX_CHARS)} characters
      </p>
      {tooLong && (
        <p role="alert">
          This is too long to check. Delete the parts you don&apos;t need. Or cancel, select only the
          offer, right-click it and choose <b>Check with HireSafe</b>.
        </p>
      )}
      {tooShort && <p role="alert">This is too short to check. Use the full offer message.</p>}
      <div className="buttons">
        <button type="button" disabled={tooLong || tooShort} onClick={() => onConfirm(text)}>
          Check this text
        </button>
        <button type="button" className="secondary" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </section>
  );
}
