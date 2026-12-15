import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

export const push = vi.fn();
let params: Record<string, string> = {};

export function setParams(next: Record<string, string>) {
  params = next;
}

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace: vi.fn(), back: vi.fn(), prefetch: vi.fn() }),
  useParams: () => params,
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  vi.unstubAllGlobals();
  window.localStorage.clear();
});
