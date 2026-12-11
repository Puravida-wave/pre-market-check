/**
 * Says that the server sent only the start of a file (`truncated` of GET /days/{day}/file), so a file is never cut silently. A table may be cut by its
 * length or by its width (columns), and the server does not say which, so the hint says both; a text is cut by its lines.
 */
export function CutHint({ what }: { what: 'rows or columns' | 'lines' }) {
  return <p className="hint">Only the start of this file is shown: it has more {what} than these.</p>
}
