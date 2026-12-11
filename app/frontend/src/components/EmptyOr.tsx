import '@shared/design/panels.css'

/**
 * A text, or the word "missing" (or the word given) when it is blank, or when the server sent none for a cell it could not fill (null). A blank
 * answer is never shown as 0 or as nothing.
 */
export function EmptyOr({ text, word = 'missing' }: { text: string | null; word?: string }) {
  return text === null || text === '' ? <span className="empty-cell">{word}</span> : <>{text}</>
}
