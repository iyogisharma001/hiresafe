"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, getCheck, type CheckResponse } from "@/lib/api/client";
import { POLL_GIVE_UP_MS, isFinished, nextDelay } from "@/lib/poll";
import { CopyReportLink } from "./CopyReportLink";
import { DeleteCheckButton, FeedbackForm } from "./ReportActions";
import { ReportDetails } from "./ReportDetails";

type ViewState =
  | { kind: "loading" }
  | { kind: "waiting"; status: string }
  | { kind: "done"; check: CheckResponse }
  | { kind: "offline" }
  | { kind: "not_found" }
  | { kind: "timed_out" }
  | { kind: "error"; message: string };

export function ReportView() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [state, setState] = useState<ViewState>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const started = Date.now();
    // The message to show if we give up while the server can't be reached.
    let offline: string | null = null;

    async function poll(attempt: number) {
      try {
        const check = await getCheck(id);
        if (cancelled) return;
        if (isFinished(check.status)) {
          setState({ kind: "done", check });
          return;
        }
        offline = null;
        setState({ kind: "waiting", status: check.status });
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiError && (err.status === 404 || err.status === 422)) {
          setState({ kind: "not_found" });
          return;
        }
        // Network blips: keep trying until the time limit.
        if (!(err instanceof ApiError && err.status === 0)) {
          setState({ kind: "error", message: err instanceof Error ? err.message : "Error" });
          return;
        }
        offline = err.message;
        setState({ kind: "offline" });
      }
      if (Date.now() - started > POLL_GIVE_UP_MS) {
        setState(offline ? { kind: "error", message: offline } : { kind: "timed_out" });
        return;
      }
      timer = setTimeout(() => void poll(attempt + 1), nextDelay(attempt));
    }

    void poll(0);
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [id]);

  return (
    <div aria-live="polite" className="flex flex-col gap-6">
      <StateView state={state} />
      {state.kind === "done" && (
        <section aria-labelledby="actions-heading" className="flex flex-col gap-4 border-t pt-4">
          <h2 id="actions-heading" className="text-xl font-semibold">
            Your check
          </h2>
          {state.check.report && <CopyReportLink />}
          {state.check.report && <FeedbackForm checkId={id} />}
          <DeleteCheckButton checkId={id} />
        </section>
      )}
    </div>
  );
}

function StateView({ state }: { state: ViewState }) {
  switch (state.kind) {
    case "loading":
      return <p role="status">Loading your check…</p>;
    case "waiting":
      return (
        <p role="status">
          {state.status === "queued" ? "Your check is in the queue…" : "Checking the message…"}{" "}
          This usually takes a few seconds.
        </p>
      );
    case "offline":
      return <p role="status">We can&apos;t reach HireSafe right now. Trying again…</p>;
    case "not_found":
      return (
        <div className="flex flex-col gap-2">
          <h2 className="text-xl font-semibold">Check not found</h2>
          <p>This check doesn&apos;t exist or has been deleted. Reports are deleted after 30 days.</p>
          <Link href="/" className="text-accent underline">
            Check another offer
          </Link>
        </div>
      );
    case "timed_out":
      return (
        <p role="alert">
          This is taking longer than expected. Refresh the page in a minute to see the result.
        </p>
      );
    case "error":
      return <p role="alert">{state.message}</p>;
    case "done":
      if (state.check.status === "failed" || !state.check.report) {
        return (
          <div className="flex flex-col gap-2">
            <h2 className="text-xl font-semibold">We couldn&apos;t finish this check</h2>
            <p>Something went wrong on our side. Please try checking the message again.</p>
            <Link href="/" className="text-accent underline">
              Check the offer again
            </Link>
          </div>
        );
      }
      return <ReportDetails report={state.check.report} />;
  }
}
