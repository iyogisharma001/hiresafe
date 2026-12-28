import type { From, View } from "../lib/session";
import { useCheck } from "../lib/use-check";
import { FirstUse } from "./FirstUse";
import { Preview } from "./Preview";
import { Problem } from "./Problem";
import { Result } from "./Result";

const EXCERPT_CHARS = 200;

export function Panel() {
  const check = useCheck();
  const { view } = check;
  return (
    <main>
      <h1>HireSafe</h1>
      {/* Always on the page, because screen readers can miss a region that appears with its text. */}
      <p className="visually-hidden" aria-live="polite">
        {announcement(view)}
      </p>
      {"from" in view && <CheckedText text={view.text} from={view.from} />}
      <Body check={check} />
      <CheckPage check={check} />
    </main>
  );
}

function announcement(view: View): string {
  if (view.kind !== "result") return "";
  const { level_label, payment_warning, summary } = view.report;
  return ["Result:", `${level_label}.`, payment_warning, summary].filter(Boolean).join(" ");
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
      return <p role="status">{view.what === "page" ? "Reading this page…" : "Reading the selected text…"}</p>;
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
    case "page-problem":
      return (
        <div role="alert">
          <h2>We couldn&apos;t read this page</h2>
          <p>{view.message}</p>
          {view.problem === "blocked" && (
            <p className="small">
              Can&apos;t see the icon? Click the puzzle piece in the toolbar. If you already clicked
              the icon, Chrome doesn&apos;t let extensions read this page.
            </p>
          )}
        </div>
      );
    case "preview":
      return (
        <Preview
          text={view.text}
          host={view.host}
          onConfirm={check.confirmPage}
          onCancel={check.cancel}
        />
      );
    case "page-changed":
      return (
        <div role="alert">
          <h2>You moved to another page</h2>
          <p>We removed the text of the earlier page, and nothing was sent.</p>
        </div>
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

// Not shown while something is being read, previewed or sent.
function CheckPage({ check }: { check: ReturnType<typeof useCheck> }) {
  const { kind } = check.view;
  if (kind === "reading" || kind === "first-use" || kind === "preview" || kind === "loading") {
    return null;
  }
  return (
    <section className="check-page">
      <button type="button" className="secondary" onClick={() => void check.checkPage()}>
        {kind === "page-problem" ? "Try again" : "Check this page"}
      </button>
      <p className="small">
        Reads the visible text of the page you are on, never form fields. You see the text first, and
        nothing is sent to HireSafe until you confirm.
      </p>
    </section>
  );
}

// Shows which text a result belongs to.
function CheckedText({ text, from }: { text: string; from: From }) {
  // Only for display: a page can have one word per line. The text we send is not changed.
  const characters = [...text.replace(/\s+/g, " ").trim()];
  const short = characters.slice(0, EXCERPT_CHARS).join("");
  return (
    <>
      {from?.moved && (
        <p role="note" className="card">
          <b>You moved to another page.</b> This is about the earlier page.
        </p>
      )}
      {from && <p className="small">Text from {from.host || "the page you checked"}</p>}
      <blockquote
        className="checked-text"
        aria-label={from ? "Text from the page you checked" : "Selected text"}
      >
        <p>{characters.length > EXCERPT_CHARS ? `${short}…` : short}</p>
      </blockquote>
    </>
  );
}

function PrivacyNote() {
  return (
    <p className="small">
      When you check a text, it is sent to HireSafe. Personal details
      are masked before it is saved. Masking is best effort and can miss some.
    </p>
  );
}
