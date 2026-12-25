"use client";

import { useState } from "react";

export function CopyReportLink() {
  const [message, setMessage] = useState("");

  async function copy() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setMessage("Link copied.");
    } catch {
      setMessage("Couldn't copy the link. Please copy the address from your browser instead.");
    }
  }

  return (
    <div className="flex flex-col items-start gap-1">
      <button
        type="button"
        onClick={copy}
        className="rounded border border-accent px-3 py-2 text-accent"
      >
        Copy report link
      </button>
      <p className="text-sm text-muted">
        Anyone with this link can open the report. It stops working after 30 days, or when you
        delete the check.
      </p>
      <p role="status" className="text-sm">
        {message}
      </p>
    </div>
  );
}
