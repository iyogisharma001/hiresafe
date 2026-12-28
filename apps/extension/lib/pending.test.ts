import { beforeEach, expect, test, vi } from "vitest";
import { KEEP_MS, PendingText } from "./pending";

let pending: PendingText;
beforeEach(() => {
  vi.useFakeTimers();
  pending = new PendingText();
});

test("text is handed over once, and only to its own window", async () => {
  pending.put(1, "a", Promise.resolve("offer"));
  expect(await pending.take(2)).toBeNull();
  expect(await pending.take(1)).toEqual({ text: "offer", clickId: "a" });
  expect(await pending.take(1)).toBeNull();
});

test("two requests at the same moment get the text once", async () => {
  pending.put(1, "a", Promise.resolve("offer"));
  const answers = await Promise.all([pending.take(1), pending.take(1)]);
  expect(answers).toEqual([{ text: "offer", clickId: "a" }, null]);
});

test("newer text replaces older text that is still being read", async () => {
  let finishOld: (text: string) => void = () => {};
  pending.put(1, "old", new Promise((resolve) => (finishOld = resolve)));
  const first = pending.take(1);
  pending.put(1, "new", Promise.resolve("new offer"));
  finishOld("old offer");
  expect(await first).toBeNull();
  expect(await pending.take(1)).toEqual({ text: "new offer", clickId: "new" });
});

test("text nobody asked for is forgotten", async () => {
  pending.put(1, "a", Promise.resolve("offer"));
  vi.advanceTimersByTime(KEEP_MS);
  expect(await pending.take(1)).toBeNull();
});
