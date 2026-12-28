import { beforeEach, expect, test, vi } from "vitest";
import type { Choice } from "./messages";
import { KEEP_MS, PendingText } from "./pending";

const chosen = (text: string): Choice => ({ what: "selection", text });
let pending: PendingText;
beforeEach(() => {
  vi.useFakeTimers();
  pending = new PendingText();
});

test("text is handed over once, and only to its own window", async () => {
  pending.put(1, "a", Promise.resolve(chosen("offer")));
  expect(await pending.take(2)).toBeNull();
  expect(await pending.take(1)).toEqual({ choice: chosen("offer"), clickId: "a" });
  expect(await pending.take(1)).toBeNull();
});

test("two requests at the same moment get the text once", async () => {
  pending.put(1, "a", Promise.resolve(chosen("offer")));
  const answers = await Promise.all([pending.take(1), pending.take(1)]);
  expect(answers).toEqual([{ choice: chosen("offer"), clickId: "a" }, null]);
});

test("newer text replaces older text that is still being read", async () => {
  let finishOld: (choice: Choice) => void = () => {};
  pending.put(1, "old", new Promise((resolve) => (finishOld = resolve)));
  const first = pending.take(1);
  pending.put(1, "new", Promise.resolve(chosen("new offer")));
  finishOld(chosen("old offer"));
  expect(await first).toBeNull();
  expect(await pending.take(1)).toEqual({ choice: chosen("new offer"), clickId: "new" });
});

test("text nobody asked for is forgotten", async () => {
  pending.put(1, "a", Promise.resolve(chosen("offer")));
  vi.advanceTimersByTime(KEEP_MS);
  expect(await pending.take(1)).toBeNull();
});
