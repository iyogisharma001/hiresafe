// Small typed client for the HireSafe API. Types come from the generated OpenAPI schema.
import type { components } from "./schema";

export type CheckResponse = components["schemas"]["CheckResponse"];
export type CreateCheckResponse = components["schemas"]["CreateCheckResponse"];
export type Report = components["schemas"]["Report"];
export type Reason = components["schemas"]["Reason"];
export type StatusResponse = components["schemas"]["StatusResponse"];
export type Verdict = components["schemas"]["FeedbackRequest"]["verdict"];

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

const NETWORK_MESSAGE =
  "We couldn't reach HireSafe. Check your connection and try again. If your internet works, "
  + "HireSafe may be down for a short time.";

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, cache: "no-store" });
  } catch {
    throw new ApiError(0, "network_error", NETWORK_MESSAGE);
  }
  if (!response.ok) {
    let code = "http_error";
    let message = "Something went wrong. Please try again.";
    try {
      const body = (await response.json()) as {
        error?: { code?: string; message?: string };
      };
      code = body.error?.code ?? code;
      message = body.error?.message ?? message;
    } catch {
      // Not JSON; keep the generic message.
    }
    throw new ApiError(response.status, code, message);
  }
  return response;
}

export async function createCheck(text: string): Promise<CreateCheckResponse> {
  const response = await request("/v1/checks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  return (await response.json()) as CreateCheckResponse;
}

export async function getCheck(id: string): Promise<CheckResponse> {
  const response = await request(`/v1/checks/${encodeURIComponent(id)}`);
  return (await response.json()) as CheckResponse;
}

export async function getStatus(): Promise<StatusResponse> {
  const response = await request("/v1/status");
  return (await response.json()) as StatusResponse;
}

export async function deleteCheck(id: string, token: string): Promise<void> {
  await request(`/v1/checks/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: { "X-Deletion-Token": token },
  });
}

export async function sendFeedback(
  id: string,
  verdict: Verdict,
  comment: string,
): Promise<void> {
  await request(`/v1/checks/${encodeURIComponent(id)}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ verdict, comment: comment.trim() || null }),
  });
}
