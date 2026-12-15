"use client";

import { useRef, useState } from "react";

// A question the student can copy and send to the recruiter, to get payment terms in writing.
export function CopyQuestion({ question }: { question: string }) {
  const [status, setStatus] = useState<"idle" | "copied" | "failed">("idle");
  const textRef = useRef<HTMLParagraphElement>(null);

  async function copy() {
    try {
      await navigator.clipboard.writeText(question);
      setStatus("copied");
    } catch {
      // Clipboard can be blocked: select the text so the student can copy it by hand.
      const node = textRef.current;
      if (node) {
        const range = document.createRange();
        range.selectNodeContents(node);
        window.getSelection()?.removeAllRanges();
        window.getSelection()?.addRange(range);
      }
      setStatus("failed");
    }
  }

  return (
    <section aria-labelledby="ask-heading" className="rounded border border-accent/40 bg-white p-3">
      <h2 id="ask-heading" className="mb-1 text-lg font-semibold">
        Ask before you continue
      </h2>
      <p className="mb-2 text-sm text-muted">
        Some offers ask for money only at a later step. Send this to the recruiter and keep their
        written answer.
      </p>
      <p ref={textRef} className="mb-2 rounded bg-slate-100 p-2">
        {question}
      </p>
      <button
        type="button"
        onClick={copy}
        className="rounded border border-accent px-3 py-2 text-accent"
      >
        Copy question
      </button>
      <p role="status" aria-live="polite" className="mt-1 text-sm">
        {status === "copied" && "Copied. Paste it into your message to the recruiter."}
        {status === "failed" && "Couldn't copy automatically. The text is selected: press Ctrl+C."}
      </p>
    </section>
  );
}
