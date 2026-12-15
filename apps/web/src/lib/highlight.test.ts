import { expect, test } from "vitest";
import { highlight } from "./highlight";

test("splits text into plain and highlighted pieces", () => {
  expect(highlight("abcdef", [{ start: 2, end: 4 }])).toEqual([
    { text: "ab", highlighted: false },
    { text: "cd", highlighted: true },
    { text: "ef", highlighted: false },
  ]);
});

test("merges overlapping ranges and ignores invalid ones", () => {
  expect(
    highlight("abcdef", [
      { start: 1, end: 3 },
      { start: 2, end: 5 },
      { start: 4, end: 99 },
    ]),
  ).toEqual([
    { text: "a", highlighted: false },
    { text: "bcde", highlighted: true },
    { text: "f", highlighted: false },
  ]);
});

test("no ranges gives the whole text unhighlighted", () => {
  expect(highlight("abc", [])).toEqual([{ text: "abc", highlighted: false }]);
});
