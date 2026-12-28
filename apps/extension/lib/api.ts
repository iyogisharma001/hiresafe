// Calls to the HireSafe API, made from the side panel using the host permission.
import { addressesFor } from "./config";
import type { CheckResponse, CreateCheckResponse } from "./shared";

export const API_URL = addressesFor(import.meta.env.MODE).api;
// A server that accepts the connection but never answers must not leave the student waiting.
const REQUEST_TIMEOUT_MS = 15_000;

export class ApiError extends Error {
  constructor(
    // 0 means we got no answer at all.
    readonly status: number,
    message: string,
    // When the server says we may try again, in milliseconds since 1970.
    readonly retryAt: number | null = null,
  ) {
    super(message);
  }
}

const NETWORK_MESSAGE =
  "We couldn't reach HireSafe. Check your internet connection and try again. If your internet " +
  "works, HireSafe may be down for a short time.";

function readRetryAfter(response: Response): number | null {
  const seconds = Number(response.headers.get("Retry-After") ?? "");
  return seconds > 0 ? Date.now() + seconds * 1000 : null;
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const timeout = AbortSignal.timeout(REQUEST_TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      cache: "no-store",
      credentials: "omit",
      signal: init.signal ? AbortSignal.any([init.signal, timeout]) : timeout,
    });
  } catch {
    throw new ApiError(0, NETWORK_MESSAGE);
  }
  if (!response.ok) {
    let message = "Something went wrong. Please try again.";
    try {
      const body = (await response.json()) as { error?: { message?: string } };
      message = body.error?.message ?? message;
    } catch {
      // Not JSON; keep the general message.
    }
    throw new ApiError(response.status, message, readRetryAfter(response));
  }
  return response;
}

async function readJson<T>(response: Response): Promise<T> {
  try {
    return (await response.json()) as T;
  } catch {
    // The connection dropped halfway through the answer.
    throw new ApiError(0, NETWORK_MESSAGE);
  }
}

export async function createCheck(text: string, signal: AbortSignal): Promise<CreateCheckResponse> {
  const response = await request("/v1/checks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
    signal,
  });
  return readJson<CreateCheckResponse>(response);
}

export async function getCheck(id: string, signal: AbortSignal): Promise<CheckResponse> {
  const response = await request(`/v1/checks/${encodeURIComponent(id)}`, { signal });
  return readJson<CheckResponse>(response);
}

export async function deleteCheck(id: string, token: string): Promise<void> {
  await request(`/v1/checks/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: { "X-Deletion-Token": token },
  });
}
