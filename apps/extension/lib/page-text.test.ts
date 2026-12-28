import { afterEach, expect, test } from "vitest";
import { visibleTextInPage } from "./page-text";

const read = (html: string, max = 1000) => {
  document.body.innerHTML = html;
  return visibleTextInPage(max).text;
};
afterEach(() => {
  document.body.innerHTML = "";
});

test("keeps lines apart and joins words inside a line", () => {
  expect(read("<h1>Offer</h1><p>Pay <b>Rs 500</b>\n now<br>today</p>")).toBe("Offer\n\nPay Rs 500 now\ntoday");
});

test.each([
  ["password box", "<input type=password value=SECRET>"],
  ["text box", "<input value=SECRET>"],
  ["text area", "<textarea>SECRET</textarea>"],
  ["drop-down list", "<select><option selected>SECRET</option></select>"],
  ["editable box", "<div contenteditable><p>SECRET</p></div>"],
  ["custom text box", "<div role=textbox><span>SECRET</span></div>"],
  ["custom drop-down list", "<div role=combobox>SECRET</div>"],
  ["script", "<script type=x>SECRET</script>"],
  ["hidden part", "<div style='display:none'>SECRET</div>"],
  ["invisible part", "<div style='visibility:hidden'>SECRET</div>"],
])("never reads a %s", (_name, html) => {
  expect(read(`<p>Offer</p><form>${html}</form><p>End</p>`)).toMatch(/^Offer\s+End$/);
});

test("stops soon after the limit on a huge page", () => {
  const text = read("<p>12345</p>".repeat(1000), 100);
  expect(text.length).toBeGreaterThan(100 - 30);
  expect(text.length).toBeLessThan(200);
});
