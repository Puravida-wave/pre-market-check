/** An empty cell is the word "empty" in a hatched tag. It is never a 0, a dash or a blank. */
export function EmptyWord({ what = 'cell' }: { what?: string }) {
  return <span className="empty-cell" role="img" aria-label={`empty ${what}`}>empty</span>
}
