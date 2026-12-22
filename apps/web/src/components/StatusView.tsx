"use client";

import { useEffect, useState } from "react";
import { getStatus, type StatusResponse } from "@/lib/api/client";

const DATABASE = { ok: "Working", not_reachable: "Not reachable" };
const WORKER = { alive: "Alive", not_running: "Not running", unknown: "Unknown" };
const VISITOR_IP = {
  proxy_header: "Read from the hosting proxy",
  direct_connection: "Read from the direct connection",
};

function indiaTime(iso: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  }).format(new Date(iso));
}

function retentionText(status: StatusResponse): string {
  if (status.retention === "unknown") return "Unknown";
  const when = status.last_retention_run ? indiaTime(status.last_retention_run) : "Never";
  return status.retention === "late" ? `${when} (late)` : when;
}

export function StatusView() {
  const [status, setStatus] = useState<StatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getStatus().then(
      (result) => !cancelled && setStatus(result),
      (err: unknown) => !cancelled && setError(err instanceof Error ? err.message : "Error"),
    );
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) return <p role="alert">{error}</p>;
  if (!status) return <p role="status">Checking…</p>;
  const rows = [
    ["Database", DATABASE[status.database]],
    ["Worker", WORKER[status.worker]],
    ["Last clean-up of expired reports (India time)", retentionText(status)],
    ["Checks today", status.checks_today === null ? "Unknown" : String(status.checks_today)],
    ["AI reading", status.ai_reading === "off" ? "Off: fixed rules only" : "On"],
    ["Visitor address for rate limits", VISITOR_IP[status.visitor_ip]],
  ];
  return (
    <>
      <p role="status" className="text-lg font-semibold">
        {status.status === "ok" ? "Everything is working" : "Something needs attention"}
      </p>
      <dl className="flex flex-col gap-3">
        {rows.map(([name, value]) => (
          <div key={name}>
            <dt className="text-sm text-muted">{name}</dt>
            <dd className="font-medium">{value}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}
