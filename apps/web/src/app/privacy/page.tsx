import type { Metadata } from "next";
import { AiPrivacy } from "@/components/AiPrivacy";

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
        <li>
          A scrambled code made from your IP address, to limit how many checks one connection can
          make. We don&apos;t save the address itself, and the code is deleted within 2 days.
        </li>
        <li>
          When you use this website, your browser, not our server, remembers a key that lets you
          delete your own checks.
        </li>
      </ul>

      <h2 className="text-xl font-semibold">What we don&apos;t keep</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>
          The original text you pasted. It is masked as soon as it reaches our server, and only
          the masked copy is saved.
        </li>
        <li>No accounts, no login and no advertising or tracking cookies.</li>
        <li>
          Our own server logs don&apos;t contain the message text, your IP address or the address of
          your report.
        </li>
      </ul>

      <h2 className="text-xl font-semibold">Who sees it</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>
          Your report has a long random address and is hidden from search engines. Anyone you
          share the address with can open it.
        </li>
        <AiPrivacy />
        <li>
          HireSafe is made to run on Railway, a hosting company outside India. Like any host, it
          carries the traffic, so it sees visitors&apos; IP addresses and may keep its own logs.
        </li>
      </ul>

      <h2 className="text-xl font-semibold">How long we keep it</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>
          Reports, the masked message and feedback are deleted automatically 30 days after the
          check, even if you shared the link.
        </li>
        <li>
          Database backups can hold deleted reports for up to 6 more days. We use backups only to
          repair the service after a failure.
        </li>
        <li>
          You can delete a check and its feedback at any time with the &quot;Delete this
          check&quot; button on the report. This works from the browser you used to create it.
          Checks made in the Chrome extension are deleted in the extension, as described below.
        </li>
      </ul>

      <h2 className="text-xl font-semibold">The HireSafe Chrome extension</h2>
      <p>Everything above also applies to checks made in the extension. In addition:</p>
      <ul className="list-disc space-y-1 pl-5">
        <li>
          It reads the text you selected, or the visible text of the page, only after you click. It
          never reads pages in the background. When it reads a whole page, it skips form fields.
        </li>
        <li>
          It sends only the text to our server, not the address of the page. The first time you
          check selected text, you see a notice and nothing is sent until you accept. After that,
          selected text is sent as soon as you choose &quot;Check with HireSafe&quot;.
        </li>
        <li>
          For a whole page, you always see the text first. You can edit it, and nothing is sent
          until you confirm.
        </li>
        <li>
          The extension saves one thing in your browser: that you accepted the notice. It
          doesn&apos;t save the text or the report there.
        </li>
        <li>
          You can delete a check in the extension until you close its panel or check something else.
          After that, it is deleted automatically after 30 days.
        </li>
        <li>
          We use the text only to check it for warning signs. We don&apos;t sell it or use it for
          advertising. Our use of information received from the extension complies with the Chrome
          Web Store User Data Policy, including the Limited Use requirements.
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
