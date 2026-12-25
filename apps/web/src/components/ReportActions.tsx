"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ApiError, deleteCheck, sendFeedback, type Verdict } from "@/lib/api/client";
import { forgetToken, loadToken } from "@/lib/token-store";

const VERDICTS: { value: Verdict; label: string }[] = [
  { value: "correct", label: "Looks right" },
  { value: "wrong", label: "Looks wrong" },
  { value: "unsure", label: "Not sure" },
];

export function FeedbackForm({ checkId }: { checkId: string }) {
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [comment, setComment] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!verdict) return;
    setState("sending");
    setError(null);
    try {
      await sendFeedback(checkId, verdict, comment);
      setState("sent");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "We couldn't save your feedback. Please try again.",
      );
      setState("idle");
    }
  }

  if (state === "sent") {
    return <p role="status">Thanks. Your feedback helps us improve the checks.</p>;
  }
  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-2">
      <fieldset className="flex flex-col gap-2">
        <legend className="font-medium">Was this result right?</legend>
        <div className="flex flex-wrap gap-3">
          {VERDICTS.map((v) => (
            <label key={v.value} className="flex items-center gap-1">
              <input
                type="radio"
                name="verdict"
                value={v.value}
                checked={verdict === v.value}
                onChange={() => setVerdict(v.value)}
              />
              {v.label}
            </label>
          ))}
        </div>
      </fieldset>
      <label htmlFor="feedback-comment" className="text-sm">
        Comment (optional, don&apos;t include personal details)
      </label>
      <textarea
        id="feedback-comment"
        rows={2}
        maxLength={1000}
        value={comment}
        onChange={(e) => setComment(e.target.value)}
        className="rounded border border-slate-400 bg-white p-2"
      />
      <button
        type="submit"
        disabled={!verdict || state === "sending"}
        className="self-start rounded border border-accent px-3 py-2 text-accent disabled:opacity-50"
      >
        Send feedback
      </button>
      {error && (
        <p role="alert" className="text-red-900">
          {error}
        </p>
      )}
    </form>
  );
}

export function DeleteCheckButton({ checkId }: { checkId: string }) {
  const router = useRouter();
  const [token] = useState(() => (typeof window === "undefined" ? null : loadToken(checkId)));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!token) {
    return (
      <p className="text-sm text-muted">
        This check can only be deleted from the browser that created it.
      </p>
    );
  }

  async function onDelete() {
    if (!token) return;
    if (!window.confirm("Delete this check and its report? This can't be undone.")) return;
    setBusy(true);
    try {
      await deleteCheck(checkId, token);
      forgetToken(checkId);
      router.push("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "We couldn't delete this check.");
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-1">
      <button
        type="button"
        onClick={onDelete}
        disabled={busy}
        className="self-start rounded border border-red-700 px-3 py-2 text-red-800 disabled:opacity-50"
      >
        Delete this check
      </button>
      {error && (
        <p role="alert" className="text-red-900">
          {error}
        </p>
      )}
    </div>
  );
}
