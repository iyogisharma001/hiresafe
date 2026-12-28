import { useCheck } from "../lib/use-check";
import { FirstUse } from "./FirstUse";
import { Problem } from "./Problem";
import { Result } from "./Result";

const EXCERPT_CHARS = 200;

export function Panel() {
  const check = useCheck();
  const { view } = check;
  return (
    <main>
      <h1>HireSafe</h1>
      {"text" in view && view.kind !== "first-use" && <CheckedText text={view.text} />}
      <Body check={check} />
    </main>
  );
}

function Body({ check }: { check: ReturnType<typeof useCheck> }) {
  const { view } = check;
  switch (view.kind) {
    case "idle":
      return (
        <>
          <h2>Check a job or internship message</h2>
          <p>
            Select the text on the page, right-click it and choose <b>Check with HireSafe</b>.
          </p>
          <p>Did you just do that? Then the text didn&apos;t reach us. Select the text again.</p>
          <PrivacyNote />
        </>
      );
    case "reading":
      return <p role="status">Reading the selected text…</p>;
    case "lost":
      return (
        <>
          <div role="alert">
            <h2>Select the text again</h2>
            <p>
              The text didn&apos;t reach this panel, and nothing was sent. Select it again, right-click
              and choose <b>Check with HireSafe</b>.
            </p>
          </div>
          <PrivacyNote />
        </>
      );
    case "first-use":
      return <FirstUse text={view.text} onAccept={check.accept} onCancel={check.cancel} />;
    case "cancelled":
      return (
        <p role="status">
          Cancelled. Nothing was sent. To check a message, select the text, right-click it and choose{" "}
          <b>Check with HireSafe</b>.
        </p>
      );
    case "loading":
      return (
        <>
          <p role="status">{view.message}</p>
          <PrivacyNote />
        </>
      );
    case "problem":
      return (
        <>
          <Problem key={view.retryAt} view={view} onRetry={check.retry} />
          <PrivacyNote />
        </>
      );
    case "result":
      return <Result key={view.id} view={view} onDelete={check.remove} />;
    case "deleted":
      return (
        <p role="status">
          This check and its report were deleted. To check something else, select the text,
          right-click it and choose <b>Check with HireSafe</b>.
        </p>
      );
  }
}

// Shows which text a result belongs to.
function CheckedText({ text }: { text: string }) {
  const characters = [...text];
  const short = characters.slice(0, EXCERPT_CHARS).join("");
  return (
    <blockquote className="checked-text" aria-label="Selected text">
      {characters.length > EXCERPT_CHARS ? `${short}…` : short}
    </blockquote>
  );
}

function PrivacyNote() {
  return (
    <p className="small">
      When you choose Check with HireSafe, the selected text is sent to HireSafe. Personal details
      are masked before it is saved. Masking is best effort and can miss some.
    </p>
  );
}
