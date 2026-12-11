import { joinNatural, plural } from '@shared/lib/format'
import type { Controls } from '../../api/controls'
import { partWords } from '../../lib/problems'
import type { Wall } from './types'

/** The walls that are down. */
export const wallsDown = (harness: readonly Wall[]): Wall[] => harness.filter((wall) => !wall.ok)

/**
 * The parts of the answer that can be null, as the server names them in `problems`. The schedule is not one of them here: Settings does not show it,
 * and Run says what GET /scheduler could not read.
 */
export const PARTS = [
  'limits',
  'alert_levels',
  'blocking',
  'owners',
  'roles',
  'people',
  'locked_actions',
  'agent_stage',
  'run_limits',
  'job_card',
  'harness',
  'agents',
  'spend',
  'handover',
] as const satisfies readonly (keyof Controls)[]

/** The parts Settings shows, each with the server's sentence in its place when it could not be read. The others' sentences are said at the top. */
export const SHOWN_PARTS: readonly (keyof Controls)[] = ['job_card', 'limits', 'roles', 'people', 'agent_stage', 'run_limits', 'spend', 'harness']

/** The parts of the answer the server could not read, in words. The harness is left out: the walls say it first. */
const unreadParts = (controls: Controls): string[] => PARTS.filter((part) => part !== 'harness' && controls[part] === null).map(partWords)

/**
 * What the system may do, from the server's own list, as the start of a sentence. The page counts nothing of the desk's figures: a count here is the rows
 * of a list. A list that was not read is not described.
 */
function lead({ locked_actions: locked }: Controls): string {
  if (locked === null) return 'A person sets the limits'
  const who = 'The agents draft and never act, and a person sets the limits'
  if (locked.length === 0) return `${who}: no action is listed as locked against them`
  return `${who}: ${plural(locked.length, 'action')} ${locked.length === 1 ? 'is' : 'are'} locked against them`
}

/**
 * What is known of the walls: how many are down, or that the walls could not be read at all, which is never "no wall is down". Empty when all of
 * them hold. Which are down is the lines under it, each said by what it holds: the key the server keeps a wall under is never a word of the page.
 */
function walls({ harness }: Controls): string {
  if (harness === null) return 'The walls of the harness could not be read, so it is not known whether one is down'
  const down = wallsDown(harness).length
  if (down === 0) return ''
  return down === 1 ? 'One wall is down' : `${down} walls are down`
}

/**
 * The sentence Settings starts with, one sentence. A wall that is down, or walls that could not be read, come before everything else. Every other part
 * that could not be read is named after it.
 */
export function settingsSentence(controls: Controls): string {
  const unread = unreadParts(controls)
  const named = unread.length > 0 ? `; could not be read: ${joinNatural(unread)}` : ''
  const wall = walls(controls)
  return `${wall === '' ? lead(controls) : wall}${named}.`
}
