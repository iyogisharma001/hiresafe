import type { Metadata } from "next";

export const metadata: Metadata = { title: "How it works" };

const LEVELS = [
  ["High risk", "Asks for money or an OTP/PIN/password, or shows several strong warning signs together."],
  ["Medium risk", "Shows some warning signs worth checking before you share anything."],
  ["Low risk", "No warning signs and at least one positive check. Not available yet: it needs the website checks we are still building."],
  ["Not enough information", "We found little or nothing to worry about, but we couldn't verify the company."],
];

export default function HowItWorks() {
  return (
    <article className="flex flex-col gap-4">
      <h1 className="text-2xl font-semibold">How HireSafe works</h1>
      <ol className="list-decimal space-y-2 pl-5">
        <li>You paste the offer message.</li>
        <li>
          Before anything else, we hide phone numbers, email names, ID and account numbers,
          addresses and names where we can detect them. This is best effort.
        </li>
        <li>
          A reading step pulls out facts such as the company, role and pay. Every fact must quote
          the message word for word, or we drop it.
        </li>
        <li>
          Fixed rules look for warning signs: requests for money, OTPs or passwords, a free email
          address used by a company, selection without an interview, early requests for Aadhaar,
          PAN or bank details, unusually high pay, pressure to act fast, and chat-only hiring.
        </li>
        <li>
          The rules, not the AI, decide the risk level. Each sign has fixed points, and the same
          message always gets the same result.
        </li>
      </ol>
      <h2 className="text-xl font-semibold">Risk levels</h2>
      <dl className="flex flex-col gap-2">
        {LEVELS.map(([term, text]) => (
          <div key={term}>
            <dt className="font-medium">{term}</dt>
            <dd className="text-muted">{text}</dd>
          </div>
        ))}
      </dl>
      <h2 className="text-xl font-semibold">Limits</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>HireSafe reads only the text you paste. It can miss scams and can flag genuine offers.</li>
        <li>It does not yet check websites or how old a domain is.</li>
        <li>Some genuine small companies use Gmail or WhatsApp, so treat those signs as a reason to confirm, not proof.</li>
        <li>The result is guidance. Always confirm through the company&apos;s official website.</li>
      </ul>
    </article>
  );
}
