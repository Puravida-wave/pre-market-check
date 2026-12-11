/** The lines of the job card: who built it, who owns it, who covers, and when the result must be ready. Set up starts it with the first two. */
interface CardLines {
  builtBy: string
  owner: string
  deputy: string
  readyBy: string
}

/** A line of the card as text. Empty, or the template's EXAMPLE text, is not filled in. */
function filled(value: unknown): string {
  const text = typeof value === 'string' ? value.trim() : ''
  return text.toUpperCase().startsWith('EXAMPLE') ? '' : text
}

export function cardOf(card: Record<string, unknown>): CardLines {
  const job = typeof card.job === 'object' && card.job !== null ? (card.job as Record<string, unknown>) : {}
  return { builtBy: filled(card.built_by), owner: filled(card.owner), deputy: filled(card.deputy_owner), readyBy: filled(job.ready_by) }
}

/** The minutes in such a line, or null when the line says something else. */
export const minutesIn = (readyBy: string): number | null => {
  const m = /^(\d+) minutes? before each open$/.exec(readyBy)
  return m ? Number(m[1]) : null
}
