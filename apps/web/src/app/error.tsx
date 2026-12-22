"use client";

import Link from "next/link";

// Shown when a page crashes. The technical error is never shown: it could hold private text.
export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-start gap-3">
      <h1 className="text-2xl font-semibold">Something went wrong</h1>
      <p>This is a problem on our side, not with your offer. Try again, or start over.</p>
      <button
        type="button"
        onClick={() => retry()}
        className="rounded bg-accent px-4 py-3 font-semibold text-white"
      >
        Try again
      </button>
      <Link href="/" className="text-accent underline">
        Check an offer
      </Link>
    </div>
  );
}
