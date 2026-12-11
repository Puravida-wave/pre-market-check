import type { CheckItem, Market, RunState } from '../../../shared/api/types'
import { hhmm, minutesOf } from '../../../shared/lib/clock'
import { holidayWeekday, marketChip } from '../chapter2'
import { CHECK, cellOf, itemOf, itemsOf, rowOf, subjectOf } from '../evidence'
import { cityOf, marketName, marketOfMic } from '../markets'
import type { Chip } from '../types'
import type { BorrowRow, DayLineData, DayRow, DayVisual } from './types'

/** The markets the line draws, in order. A group is one row: the markets that keep the same hours. */
const GROUPS = [['XLON', 'XETR'], ['XNAS', 'XNYS'], ['XTKS']]

const minutesIn = (iso: string | null | undefined): number | null => (hhmm(iso) ? minutesOf(hhmm(iso)) : null)

/** What the market is doing, in a few words after its chip. */
function marketDetail(market: Market): string {
  const open = hhmm(market.open_utc)
  const close = hhmm(market.close_utc)
  switch (market.phase) {
    case 'pre_open': return `opens at ${open}${market.minutes_to_open != null ? `, in ${Math.round(market.minutes_to_open)} min` : ''}`
    case 'in_session': return `open since ${open}, closes at ${close}`
    case 'post_close': return `traded ${open} to ${close}, closed`
    case 'holiday': return 'shut today for a holiday'
    default: return ''
  }
}

function marketRow(run: RunState, mics: string[]): DayRow | null {
  const found = mics.map((mic) => marketOfMic(run, mic)).filter((m): m is Market => m !== undefined)
  const first = found[0]
  if (!first?.mic) return null
  const from = minutesIn(first.open_utc)
  const to = minutesIn(first.close_utc)
  const holiday = holidayWeekday(itemOf(run, `${CHECK.hours}:${first.mic}`))
  return {
    key: first.mic,
    label: found.length > 1 ? `${cityOf(first.mic)} and ${marketName(found[1]!.mic ?? '')}` : cityOf(first.mic),
    chip: marketChip(first, found.length > 1),
    detail: marketDetail(first),
    segments: from !== null && to !== null ? [{ from, to, tone: first.phase === 'in_session' ? 'open' : 'quiet', text: `${hhmm(first.open_utc)} to ${hhmm(first.close_utc)}` }] : [],
    marks: [],
    holiday: holiday ? `Shut ${holiday}, a holiday` : null,
  }
}

/** The clock the run judged every market at. */
const runClock = (run: RunState | null, fallback: string): string => run?.run?.at || fallback

/** The 24 hour line: one row for each market, and a NOW line at the clock of the run. */
function marketLine(run: RunState, clock: string): DayLineData {
  return { rows: GROUPS.flatMap((mics) => marketRow(run, mics) ?? []), now: { at: minutesOf(clock), label: clock } }
}

const borrowRow = (item: CheckItem): BorrowRow[] => {
  const row = rowOf(item, 'borrow_check.csv')
  if (!row) return []
  const approved = cellOf(row, 'ApprovedBorrowDollars')
  return [{ bank: subjectOf(item), line: row.line, asked: cellOf(row, 'RequestedBorrowDollars'), approved: approved === '' ? null : approved }]
}

/** The borrow rows as they arrived: an empty cell stays empty. A spreadsheet would show it as 0. */
const borrowRows = (run: RunState): BorrowRow[] => itemsOf(run, CHECK.borrow).flatMap(borrowRow)

const chipWords = (chip: Chip | null): string => (chip ? chip.label.toLowerCase() : '')

export function dayVisual(run: RunState | null, clock: string): DayVisual | null {
  if (!run?.run || !run.markets.length) return null
  const line = marketLine(run, runClock(run, clock))
  const borrow = borrowRows(run)
  const blank = borrow.filter((b) => b.approved === null).map((b) => b.bank)
  const where = line.rows.map((r) => `${r.label} ${chipWords(r.chip)}`).join(', ')
  const empty = blank.length ? ` ${blank.join(' and ')}'s approved cell is empty: a spreadsheet would show 0.` : ''
  return { kind: 'day', line, borrow, summary: `At ${line.now?.label} UTC: ${where}.${empty}` }
}

interface MarketCell {
  key: string
  name: string
  chip: Chip
  detail: string
}

/** Every market the run knows, with where it is in its day: for the strip at the top of the daily view. */
export const marketCells = (run: RunState | null): MarketCell[] =>
  (run?.markets ?? []).flatMap((m) => (m.mic ? [{ key: m.mic, name: marketName(m.mic), chip: marketChip(m), detail: marketDetail(m) }] : []))
