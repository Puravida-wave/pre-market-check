import type { ActivityEvent } from '../../../shared/api/types'

/** A line of the agents' own run: what the app relays of the agents, and every call the guard logged in the run's session, which the server marks. */
export const isRun = (e: ActivityEvent): boolean => e.source === 'agent' || e.run === true

/** Who made a call, as the page says it. The guard's log names the session's own Claude "agent": `lead` is what that is on this page. */
export const whoOf = (e: ActivityEvent, lead: string): string => (e.actor === 'agent' || !e.actor ? lead : e.actor)

const TYPED = /^ran (python3 -m premarket run \S.*)$/

/**
 * The run of the code checks a call made, if it made one: the command as it was typed, or nothing typed when the app's own button ran them.
 * Null for every other call, and for one the guard stopped.
 */
export function checksRun(e: ActivityEvent): { command: string | null } | null {
  if (e.blocked || e.kind !== 'command') return null
  if (e.source === 'engine') return e.text.startsWith('ran steps ') ? { command: null } : null
  if (e.source !== 'hook') return null
  const typed = TYPED.exec(e.text)
  return typed ? { command: typed[1]! } : null
}
