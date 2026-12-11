import type { CheckItem, Evidence, RunState } from '../../shared/api/types'
import { hhmm } from '../../shared/lib/clock'
import { capital } from '../../shared/lib/format'
import { CHECK, cellOf, itemsOf, rowOf, subjectOf } from './evidence'
import { cityOf, downServices, engineNamed, marketOfEngine, marketOfMic, regionOfEngine } from './markets'
import { ATTENTION, QUIET, fileCite, serviceWords } from './shared'
import type { Chip, ItemCard } from './types'

interface Alert {
  item: CheckItem
  row: Evidence
  name: string
  level: string
  acknowledged: boolean
  /** When it was raised, as the file says. */
  at: string
}

/** The levels the desk reads as red. */
export const isRed = (level: string): boolean => level === 'Critical' || level === 'Error'

/** Every alert the check read, from its row of the alerts file. */
export function alertsOf(run: RunState | null): Alert[] {
  return itemsOf(run, CHECK.alerts).flatMap((item) => {
    const row = rowOf(item, 'alerts_check.csv')
    return row ? [{ item, row, name: cellOf(row, 'alertObjectName') || subjectOf(item), level: cellOf(row, 'level'), acknowledged: cellOf(row, 'acknowledged').toLowerCase() === 'true', at: cellOf(row, 'timestamp') }] : []
  })
}

/** The alerts nobody has acknowledged, the red ones first, the newest first within each. */
export function unacknowledged(run: RunState | null): Alert[] {
  return alertsOf(run).filter((a) => !a.acknowledged).sort((a, b) => Number(isRed(b.level)) - Number(isRed(a.level)) || b.at.localeCompare(a.at))
}

const micOf = (name: string): string => /^(X[A-Z]{3})_/.exec(name)?.[1] ?? ''

/** The alert in the words of the desk: London market data, the US trading engine, or its own name. */
export function alertTitle(alert: Alert, run: RunState | null): string {
  const mic = micOf(alert.name)
  if (mic) return `${cityOf(mic)} ${/^X[A-Z]{3}_MD/.test(alert.name) ? 'market data' : alert.name.slice(5).toLowerCase()}`
  const engine = engineNamed(run, alert.name)
  const region = regionOfEngine(engine)
  return region ? `${region} trading engine` : alert.name
}

/** Where the alert stands against the day: the market it is about, and when that opens. */
export function marketOfAlert(alert: Alert, run: RunState | null) {
  const mic = micOf(alert.name)
  return mic ? marketOfMic(run, mic) : marketOfEngine(run, engineNamed(run, alert.name))
}

const opensLine = (alert: Alert, run: RunState | null): string => {
  const market = marketOfAlert(alert, run)
  return market?.mic && market.open_utc ? `${cityOf(market.mic)} opens at ${hhmm(market.open_utc)}.` : ''
}

/** Alpha strength that fell, from the two files the alpha check read. */
function alphaLine(alert: Alert, run: RunState | null): string {
  const item = itemsOf(run, '9').find((i) => i.item_id.startsWith(`9:${alert.name}:`) && i.state === 'discrepancy')
  if (!item) return ''
  const now = cellOf(rowOf(item, 'alpha_strength_current.csv'), 'strength')
  const before = cellOf(rowOf(item, 'alpha_strength_previous.csv'), 'strength')
  const fell = now !== '' && before !== '' && Number(now) < Number(before) ? `Alpha strength fell from ${before} to ${now}.` : ''
  return [fell, item.blocking === false ? "Doesn't block trading." : ''].filter(Boolean).join(' ')
}

/** The one sentence about what the alert means today: what is down, what is open, what does not block. */
function consequence(alert: Alert, run: RunState | null): string {
  if (micOf(alert.name)) return [alert.acknowledged ? '' : 'Nobody has acknowledged it.', opensLine(alert, run)].filter(Boolean).join(' ')
  const engine = engineNamed(run, alert.name)
  if (engine) return [downServices(engine).map((s) => `${capital(serviceWords(s))} down.`)[0] ?? '', opensLine(alert, run)].filter(Boolean).join(' ')
  return alphaLine(alert, run)
}

/** An engine alert that is not yet due is judged by its engine: it waits for the open of its market, and meanwhile it is an open incident for its owner. */
const incidentOf = (alert: Alert, run: RunState | null): { owner: string; opens: string; city: string } | null => {
  const engine = engineNamed(run, alert.name)
  if (!engine || (engine.state ?? alert.item.state) !== 'not_yet_due') return null
  const market = marketOfAlert(alert, run)
  return { owner: engine.owner ?? alert.item.owner ?? '', opens: hhmm(market?.open_utc), city: market?.mic ? cityOf(market.mic) : '' }
}

/** An engine alert is judged by its engine: one that is not yet due waits for the open of its market. */
function chipOf(alert: Alert, run: RunState | null): Chip {
  if (incidentOf(alert, run)) return QUIET('Open incident')
  return alert.item.state === 'discrepancy' || alert.item.state === 'missing_evidence' ? ATTENTION('Not acknowledged') : QUIET('Can wait')
}

/** What an open incident means today: it goes to its owner now, it does not count against the market it is not yet due for, and it blocks that market at its open. */
function incidentLine(incident: { owner: string; opens: string; city: string }): string {
  const sent = incident.owner ? `Sent to ${incident.owner} now as an open incident.` : 'An open incident.'
  const blocks = incident.city && incident.opens ? ` It blocks ${incident.city} when it opens at ${incident.opens}, not before.` : ''
  return `${sent}${blocks}`
}

export function alertCard(alert: Alert, run: RunState | null): ItemCard {
  const incident = incidentOf(alert, run)
  const down = engineNamed(run, alert.name) ? downServices(engineNamed(run, alert.name))[0] : ''
  const text = incident
    ? [`${alert.level}, raised ${hhmm(alert.at)}.`, down ? `${capital(serviceWords(down))} down.` : '', incidentLine(incident)].filter(Boolean).join(' ')
    : [`${alert.level}, raised ${hhmm(alert.at)}.`, consequence(alert, run)].filter(Boolean).join(' ')
  return { key: alert.item.item_id, chip: chipOf(alert, run), title: alertTitle(alert, run), text, cite: fileCite('alerts_check.csv', [alert.row.line]) }
}
