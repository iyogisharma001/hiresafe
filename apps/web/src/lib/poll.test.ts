import { expect, test } from "vitest";
import { isFinished, nextDelay } from "./poll";

test("delay grows by 1.5x and is capped at 5 seconds", () => {
  expect([0, 1, 2, 3, 4, 5, 10].map(nextDelay)).toEqual([1000, 1500, 2250, 3375, 5000, 5000, 5000]);
});

test("finished statuses", () => {
  expect(["complete", "partial", "failed"].every(isFinished)).toBe(true);
  expect(["queued", "running"].some(isFinished)).toBe(false);
});
