/** The words a name box shows as a hint, which are not a name. The server refuses them too. */
const PLACEHOLDER = /^(?:(?:your|first and last|full)\s+)?name$/i

// The name of a person who decides.
export function validateApprover(name: string): string | null {
  const trimmed = name.trim()
  if (!trimmed) return 'Type your name. A decision always needs a person.'
  if (trimmed.length < 2) return 'Type your full name.'
  if (PLACEHOLDER.test(trimmed)) return 'Type your own name, not the hint.'
  if (trimmed.length > 80) return 'That name is too long.'
  return null
}
