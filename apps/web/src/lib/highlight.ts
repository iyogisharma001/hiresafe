// Split text into plain and highlighted pieces from evidence offsets.
// The result is rendered as text nodes, never as HTML.
export type Piece = { text: string; highlighted: boolean };

export function highlight(
  text: string,
  ranges: { start: number; end: number }[],
): Piece[] {
  const sorted = ranges
    .filter((r) => r.start >= 0 && r.end <= text.length && r.start < r.end)
    .sort((a, b) => a.start - b.start);
  const merged: { start: number; end: number }[] = [];
  for (const r of sorted) {
    const last = merged[merged.length - 1];
    if (last && r.start <= last.end) {
      last.end = Math.max(last.end, r.end);
    } else {
      merged.push({ ...r });
    }
  }
  const pieces: Piece[] = [];
  let cursor = 0;
  for (const r of merged) {
    if (r.start > cursor) pieces.push({ text: text.slice(cursor, r.start), highlighted: false });
    pieces.push({ text: text.slice(r.start, r.end), highlighted: true });
    cursor = r.end;
  }
  if (cursor < text.length) pieces.push({ text: text.slice(cursor), highlighted: false });
  return pieces;
}
