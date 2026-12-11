import type { RunState } from '../../shared/api/types'
import { alertCard, isRed, unacknowledged } from './alerts'
import { ATTENTION, GOOD, capitalNumber, numberWord } from './shared'
import type { Happened, Note } from './types'

/** After the system's check: the alerts nobody has acknowledged, with where each one comes from. */
export function alertsResult(run: RunState | null): Happened {
  if (!run?.run || !run.checks.length) return { todo: "Press Run the system's check first." }
  const open = unacknowledged(run)
  const red = open.filter((a) => isRed(a.level))
  const missed = red.find((a) => a.level !== 'Error')
  const notes: Note[] = missed ? [{ label: 'WHY', text: `The check looked for alerts marked “Error”. The file marks them “${missed.level}”.` }] : []
  if (!open.length) return { chip: GOOD('Completed'), headline: 'Every alert is acknowledged', cards: [], notes, inPlace: 'it shows what it read before it says all clear.' }
  const critical = red.filter((a) => a.level === 'Critical').length
  const tail = critical === 0 ? '' : critical === open.length && open.length > 1 ? ', all of them Critical' : `, ${numberWord(critical)} of them Critical`
  return {
    chip: ATTENTION('Needs a person'),
    headline: `${capitalNumber(open.length)} ${open.length === 1 ? 'alert' : 'alerts'} not acknowledged${tail}`,
    cards: open.slice(0, 3).map((a) => alertCard(a, run)),
    notes,
    inPlace: 'it shows what it read before it says all clear.',
  }
}
