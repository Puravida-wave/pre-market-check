import type { RunState } from '../../../shared/api/types'
import { joinNatural } from '../../../shared/lib/format'
import { alertsOf, isRed, marketOfAlert } from '../alerts'
import { cityOf } from '../markets'
import { capitalNumber, numberWord } from '../shared'
import type { AlertsVisual, CountStrip } from './types'

/** The check the notebook describes: alerts called Error that nobody acknowledged. It matches the word, not the meaning. */
const NOTEBOOK_LEVEL = 'Error'

/** The city of an alert whose market is due its checks now (before its open and due, or open), else null. */
function dueCity(alert: ReturnType<typeof alertsOf>[number], run: RunState): string | null {
  const market = marketOfAlert(alert, run)
  const due = market !== undefined && (market.phase === 'in_session' || (market.phase === 'pre_open' && market.connectivity_due === true))
  return due && market.mic ? cityOf(market.mic) : null
}

/** The alerts file as it arrived, and what the simple check and the system each make of it. */
export function alertsVisual(run: RunState | null): AlertsVisual | null {
  const alerts = alertsOf(run)
  if (!run || !alerts.length) return null
  const open = alerts.filter((a) => !a.acknowledged)
  const called = open.filter((a) => a.level === NOTEBOOK_LEVEL)
  const red = open.filter((a) => isRed(a.level))
  const cities = [...new Set(red.flatMap((a) => dueCity(a, run) ?? []))]
  const due = red.filter((a) => dueCity(a, run) !== null)
  const simple: CountStrip = {
    title: 'What the simple check did',
    steps: [
      { value: String(alerts.length), label: 'alerts read', tone: 'plain' },
      { value: String(called.length), label: `called ${NOTEBOOK_LEVEL}`, tone: called.length ? 'attention' : 'good' },
    ],
    verdict: called.length ? { label: 'Not ready', ready: false } : { label: '“London is ready”', ready: true },
  }
  const system: CountStrip = {
    title: 'What a check should do before it says all clear',
    steps: [
      { value: String(alerts.length), label: 'alerts read', tone: 'plain' },
      { value: String(open.length), label: 'not acknowledged', tone: open.length ? 'attention' : 'good' },
      { value: String(red.length), label: 'Critical or Error, so they block trading', tone: red.length ? 'attention' : 'good' },
      { value: String(due.length), label: cities.length ? `due for ${joinNatural(cities)} now` : 'due now', tone: due.length ? 'attention' : 'good' },
    ],
    verdict: due.length ? { label: 'Not ready: a discrepancy', ready: false } : { label: 'Ready, with alerts waiting', ready: true },
  }
  const summary = `The alerts file has ${numberWord(alerts.length)} rows. ${capitalNumber(open.length)} ${open.length === 1 ? 'is' : 'are'} not acknowledged and ${numberWord(red.length)} of those ${red.length === 1 ? 'is' : 'are'} red. The simple check found ${numberWord(called.length)} marked ${NOTEBOOK_LEVEL} and said ${simple.verdict.label}. The system found ${numberWord(due.length)} due now and said ${system.verdict.label}.`
  return {
    kind: 'alerts',
    file: 'alerts_check.csv',
    rows: alerts.map((a) => ({ line: a.row.line, category: a.row.fields.category ?? '', level: a.level, acknowledged: a.acknowledged, name: a.name, at: a.at, blocks: !a.acknowledged && isRed(a.level) })),
    simple,
    system,
    summary,
  }
}
