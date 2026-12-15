import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy" };

// Describes only what the code does today. Update this page whenever that changes.
export default function Privacy() {
  return (
    <article className="flex flex-col gap-4">
      <h1 className="text-2xl font-semibold">Privacy</h1>
      <p>This page describes what HireSafe does today, in plain language.</p>

      <h2 className="text-xl font-semibold">What we keep</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>
          A masked copy of the message you paste. We hide phone numbers, the name part of email
          addresses, UPI handles, Aadhaar, PAN and account numbers, addresses and names where we
          can detect them. This is best effort: some personal details may be missed.
        </li>
        <li>The report we produce from that masked copy.</li>
        <li>Feedback you choose to send. Comments are masked the same way.</li>
      </ul>

      <h2 className="text-xl font-semibold">What we don&apos;t keep</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>
          The original text you pasted. It is masked as soon as it reaches our server, and only
          the masked copy is saved.
        </li>
        <li>No accounts, no login and no advertising or tracking cookies.</li>
        <li>We don&apos;t write the message text into our server logs.</li>
      </ul>

      <h2 className="text-xl font-semibold">Who sees it</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>
          Your report has a long random address and is hidden from search engines. Anyone you
          share the address with can open it.
        </li>
        <li>
          The AI reading step currently runs on our own server with a built-in test component.
          Your text is not sent to an outside AI company. We will update this page before that
          changes.
        </li>
      </ul>

      <h2 className="text-xl font-semibold">How long we keep it</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>
          Reports stay until you delete them. Automatic deletion is not switched on yet.
        </li>
        <li>
          You can delete a check and its feedback at any time with the &quot;Delete this
          check&quot; button on the report. This works from the browser you used to create it.
        </li>
      </ul>

      <h2 className="text-xl font-semibold">If you have lost money</h2>
      <p>
        Call the national cybercrime helpline 1930 or report at{" "}
        <a href="https://cybercrime.gov.in" className="text-accent underline">
          https://cybercrime.gov.in
        </a>
        .
      </p>
    </article>
  );
}
