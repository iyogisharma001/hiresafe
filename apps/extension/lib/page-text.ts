// More than this can't be edited comfortably in the panel, so we ask for a selection instead.
export const MAX_PAGE_CHARS = 100_000;

/**
 * Runs inside the page, so it can't use anything defined outside it. Returns the visible text.
 * It walks the page instead of using innerText, because innerText includes drop-down lists and
 * boxes people type in, such as an email being written.
 */
export function visibleTextInPage(maxChars: number): { url: string; text: string } {
  const NEVER_READ =
    "input, textarea, select, datalist, option, script, style, noscript, template, iframe, " +
    "object, [contenteditable]:not([contenteditable='false']), [role='textbox'], " +
    "[role='searchbox'], [role='combobox'], [role='listbox'], [role='spinbutton']";
  let text = "";

  function walk(node: Node, visible: boolean, keepSpaces: boolean): void {
    if (text.length > maxChars) return;
    if (node instanceof Text) {
      if (visible) text += keepSpaces ? node.data : node.data.replace(/\s+/g, " ");
      return;
    }
    if (!(node instanceof Element) || node.matches(NEVER_READ)) return;
    if (node.tagName === "BR") {
      text += "\n";
      return;
    }
    const style = getComputedStyle(node);
    if (style.display === "none") return;
    const cell = style.display === "table-cell";
    const ownLine = !cell && !/^(inline|contents|ruby)/.test(style.display);
    if (ownLine) text += "\n";
    for (const child of node.childNodes) {
      walk(child, style.visibility !== "hidden", style.whiteSpace.startsWith("pre"));
    }
    if (ownLine) text += "\n";
    if (cell) text += " ";
  }

  if (document.body) walk(document.body, true, false);
  text = text
    .replace(/[^\S\n]+/g, " ")
    .replace(/ ?\n ?/g, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
  return { url: location.href, text };
}
