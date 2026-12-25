import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex flex-col items-start gap-3">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p>The address may be mistyped or incomplete.</p>
      <p>
        Looking for a report? Copy the whole link again. Reports are deleted after 30 days, or
        earlier if the person who made them deletes them.
      </p>
      <Link href="/" className="rounded bg-accent px-4 py-3 font-semibold text-white">
        Check an offer
      </Link>
    </div>
  );
}
