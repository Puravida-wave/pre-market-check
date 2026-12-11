import type { RunState, Schedule, ScheduledRun } from '../../../shared/api/types'
import { hhmm, minutesOf, opensOf } from '../../../shared/lib/clock'
import { cardOf, minutesIn } from '../card'
import type { Facts } from '../types'
import type { DayMark, DayRow, RunsVisual } from './types'

const clockOfMinutes = (m: number): string => `${String(Math.floor(m / 60) % 24).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`

/** The runs of the first day the schedule shows: the next five can reach into a second day. */
function firstDay(schedule: Schedule | null): ScheduledRun[] {
  if (!schedule || schedule.is_example || !schedule.next.length) return []
  const day = schedule.next[0]!.at.slice(0, 10)
  return schedule.next.filter((r) => r.at.slice(0, 10) === day && hhmm(r.at))
}

/** The next runs on a 24 hour line, against each market's open and the time the result must be ready by. */
export function runsVisual(facts: Facts, run: RunState | null = facts.run): RunsVisual | null {
  const card = cardOf(facts.card)
  const ready = minutesIn(card.readyBy)
  const opens = opensOf(run?.markets ?? [])
  const runs = firstDay(facts.schedule)
  const openMarks: DayMark[] = opens.flatMap((o) => [
    { at: minutesOf(o.at), text: `${o.city} opens ${o.at}`, tone: 'open' as const },
    ...(ready === null ? [] : [{ at: minutesOf(o.at) - ready, text: `ready by ${clockOfMinutes(minutesOf(o.at) - ready)}`, tone: 'ready' as const }]),
  ])
  const runMarks: DayMark[] = runs.map((r) => ({ at: minutesOf(hhmm(r.at)), text: `${r.job} ${hhmm(r.at)}`, tone: 'run' }))
  const rows: DayRow[] = [
    { key: 'opens', label: 'Markets', chip: null, detail: '', segments: [], marks: openMarks, holiday: null },
    { key: 'runs', label: 'The system', chip: null, detail: runs.length ? 'runs by itself' : 'no schedule yet', segments: [], marks: runMarks, holiday: null },
  ]
  const note = runs.length ? null : 'No schedule yet. Set when it runs by itself, and the runs appear here.'
  const where = runs.length ? `The system runs by itself at ${runs.map((r) => `${hhmm(r.at)} for ${r.job}`).join(' and ')} (UTC).` : 'No schedule is set yet.'
  const opensText = opens.map((o) => `${o.city} opens at ${o.at}`).join(' and ')
  return {
    kind: 'runs',
    line: { rows, now: null },
    card,
    note,
    summary: `${opensText}. ${where}${ready === null ? '' : ` The result must be ready ${ready} minutes before each open.`}`,
  }
}
