import './placeholder.css'

/** The lines a placeholder may have, each with the width it takes of the card, so that a block reads as words and not as a bar: fixed, so it never moves. */
export const PLACEHOLDER_LINES = [
  { key: 'first', width: 'w-full' },
  { key: 'second', width: 'w-most' },
  { key: 'third', width: 'w-half' },
  { key: 'fourth', width: 'w-full' },
  { key: 'fifth', width: 'w-most' },
  { key: 'sixth', width: 'w-half' },
  { key: 'seventh', width: 'w-full' },
  { key: 'eighth', width: 'w-most' },
] as const

/**
 * Lines that hold the place of words that are being read, as many as asked for (at most eight). They are grey blocks, still, in the light theme, and
 * hidden from a screen reader: what is said of the reading is said in words by the part or the screen that draws them.
 */
export function PlaceholderLines({ lines }: { lines: number }) {
  return (
    <div className="dx-placeholder" aria-hidden="true">
      {PLACEHOLDER_LINES.slice(0, lines).map((line) => <span key={line.key} className={`dx-placeholder-line ${line.width}`} data-placeholder="line" />)}
    </div>
  )
}
