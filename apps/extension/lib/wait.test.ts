import { expect, test } from "vitest";
import { describeWait } from "./wait";

test.each([
  [400, "1 second"],
  [59_000, "59 seconds"],
  [61_000, "2 minutes"],
  [3_600_000, "1 hour"],
  [82_800_000, "23 hours"],
])("%i ms is described as %s", (ms, words) => {
  expect(describeWait(ms)).toBe(words);
});
