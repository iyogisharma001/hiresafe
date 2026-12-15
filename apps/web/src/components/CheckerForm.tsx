"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ApiError, createCheck } from "@/lib/api/client";
import { EXAMPLES } from "@/lib/examples";
import { saveToken } from "@/lib/token-store";

export const MIN_CHARS = 20;
export const MAX_CHARS = 20_000;

export function CheckerForm() {
  const router = useRouter();
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = text.trim();
    if (trimmed.length < MIN_CHARS) {
      setError("Paste the full offer message so we can check it.");
      return;
    }
    if (trimmed.length > MAX_CHARS) {
      setError(`This is too long. Paste at most ${MAX_CHARS.toLocaleString("en-IN")} characters.`);
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const created = await createCheck(trimmed);
      saveToken(created.id, created.deletion_token);
      router.push(`/report/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-3">
      <label htmlFor="offer-text" className="font-medium">
        Paste the offer message or email
      </label>
      <p id="offer-help" className="text-sm text-muted">
        English, Hindi or Hinglish. Before checking, we hide phone numbers, email names, ID numbers
        and names where we can detect them. This is best effort.
      </p>
      <textarea
        id="offer-text"
        name="text"
        rows={9}
        value={text}
        onChange={(e) => setText(e.target.value)}
        aria-describedby={error ? "offer-help offer-error" : "offer-help"}
        aria-invalid={error ? true : undefined}
        className="w-full rounded border border-slate-400 bg-white p-3 text-base"
        placeholder="Dear candidate, you have been selected…"
      />
      <p className="text-right text-sm text-muted" aria-live="polite">
        {text.trim().length.toLocaleString("en-IN")} / {MAX_CHARS.toLocaleString("en-IN")}{" "}
        characters
      </p>
      {error && (
        <p id="offer-error" role="alert" className="rounded border border-red-700 bg-red-50 p-3 text-red-900">
          {error}
        </p>
      )}
      <button
        type="submit"
        disabled={submitting}
        className="rounded bg-accent px-4 py-3 text-lg font-semibold text-white disabled:opacity-60"
      >
        {submitting ? "Sending…" : "Check this offer"}
      </button>
      <p className="text-sm text-muted">
        Uploading a PDF or screenshot is coming soon. For now, copy and paste the text.
      </p>

      <fieldset className="mt-4 rounded border border-slate-300 p-3">
        <legend className="px-1 text-sm font-medium">Try an example (fictional)</legend>
        <p className="mb-2 text-sm text-muted">
          These are made-up messages. The companies and people in them are not real.
        </p>
        <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
          {EXAMPLES.map((example) => (
            <button
              key={example.id}
              type="button"
              onClick={() => {
                setText(example.text);
                setError(null);
              }}
              className="rounded border border-accent px-3 py-2 text-left text-sm text-accent"
            >
              Fictional example: {example.label}
            </button>
          ))}
        </div>
      </fieldset>
    </form>
  );
}
