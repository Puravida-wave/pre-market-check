import type { CheckItem, Market, RunState, Setting } from '../../shared/api/types'
import { CITY_OF_MIC, hhmm, plusMinutes } from '../../shared/lib/clock'
import { RECHECK_SETTING } from '../chapters/content'
import { num } from '../../shared/lib/format'
import { CHECK, cellOf, itemOf, numberIn, rowOf, rowsOf } from './evidence'
import { cityOf, downServices, engineOfMic } from './markets'
import { ATTENTION, GOOD, QUIET, cardOfItem, fileCite, hasNoLimit, serviceWords, stateChip, weekdayOf } from './shared'
import type { Chip, Happened, ItemCard } from './types'

const HEADLINE_MARKETS = Object.keys(CITY_OF_MIC)

/** Where a market is in its day: before its open and due, before its open and not yet due, open, or closed. `several` says the chip is for a group of markets. */
export function marketChip(market: Market, several = false): Chip {
  switch (market.phase) {
    case 'pre_open': return market.connectivity_due === false ? QUIET('Not yet due') : GOOD(several ? 'Before their open' : 'Before its open')
    case 'in_session': return GOOD('Open')
    case 'post_close': case 'holiday': return QUIET('Closed')
    default: return QUIET('Unknown')
  }
}

/** A holiday the market's own file shows: the day before it traded, if its row says it was shut. */
function holidayLine(hours: CheckItem | undefined): string {
  const day = holidayWeekday(hours)
  return day ? `Shut on ${day} for a holiday.` : ''
}

/** The weekday of a day the market's own file shows as shut: "Tuesday". Null when it shows none. */
export function holidayWeekday(hours: CheckItem | undefined): string | null {
  const shut = rowsOf(hours, 'trading_hours.csv').find((r) => cellOf(r, 'IsValidDay').toLowerCase() === 'false')
  return shut ? weekdayOf(cellOf(shut, 'TradingDate')) : null
}

function marketText(market: Market, run: RunState, hours: CheckItem | undefined): string {
  const opens = market.open_utc ? `Opens at ${hhmm(market.open_utc)}.` : ''
  if (market.phase === 'pre_open' && market.connectivity_due === false) {
    const down = downServices(engineOfMic(run, market.mic ?? ''))[0]
    return `${opens} ${down ? `Its ${serviceWords(down)} is down, but that isn't a fault yet.` : "Its checks aren't due yet."}`
  }
  if (market.phase === 'pre_open') return `${opens} Its checks are due now.`
  if (market.phase === 'post_close') return [holidayLine(hours), `Traded ${hhmm(market.open_utc)} to ${hhmm(market.close_utc)}, now closed.`].filter(Boolean).join(' ')
  if (market.phase === 'holiday') return 'Shut today for a holiday.'
  return opens
}

function marketCard(market: Market, run: RunState): ItemCard {
  const hours = itemOf(run, `${CHECK.hours}:${market.mic}`)
  return { key: market.mic ?? market.region, chip: marketChip(market), title: cityOf(market.mic ?? ''), text: marketText(market, run, hours).trim(), cite: fileCite('trading_hours.csv', rowsOf(hours, 'trading_hours.csv').map((r) => r.line)) }
}

/** After Load: the files read as they arrived, and where each headline market is in its day. */
export function loadedResult(run: RunState | null): Happened {
  if (!run?.run || !run.checks.length) return { todo: 'Press Load first.' }
  const files = run.totals?.files ?? run.run.inputs?.length ?? 0
  return {
    chip: GOOD('Loaded'),
    headline: files ? `${files} files read exactly as they arrived` : 'The morning is loaded',
    cards: HEADLINE_MARKETS.flatMap((mic) => run.markets.filter((m) => m.mic === mic)).map((m) => marketCard(m, run)),
    notes: [],
  }
}

const borrowRow = (item: CheckItem) => rowOf(item, 'borrow_check.csv')

function brokerText(item: CheckItem): string {
  const asked = numberIn(cellOf(borrowRow(item), 'RequestedBorrowDollars'))
  const approved = numberIn(cellOf(borrowRow(item), 'ApprovedBorrowDollars'))
  if (approved === null) return `Asked for ${asked === null ? 'an amount' : num(asked)}. The approved cell is blank: no answer yet.`
  return `Approved ${num(approved)} of ${asked === null ? 'what was asked' : num(asked)}.${hasNoLimit(item) ? ` ${item.notes}` : ''}`
}

export const brokerCard = (item: CheckItem, extra = ''): ItemCard => cardOfItem(item, [brokerText(item), extra].filter(Boolean).join(' '), 'borrow_check.csv')

/** UBS's line and J.P. Morgan's, as the borrow check read them. A blank is never a zero. */
export function ubsResult(run: RunState | null, settings: Setting[] | null = null, clock: string | null = null): Happened {
  const ubs = itemOf(run, `${CHECK.borrow}:UBS`)
  if (!run?.run || !ubs) return { todo: 'Press Load first.' }
  const blank = ubs.state === 'missing_evidence'
  // A partial approval has no verdict without a limit: J.P. Morgan and Goldman Sachs are missing evidence too, until a person sets one.
  const others = ['J.P. Morgan', 'Goldman Sachs'].map((name) => itemOf(run, `${CHECK.borrow}:${name}`)).filter((i): i is CheckItem => i !== undefined)
  // What the person set in the second chapter, shown on the card it is about: when the system looks at UBS again, and who said so.
  const recheck = settingNamed(settings, RECHECK_SETTING)
  const start = hhmm(run.run.at) || clock || ''
  const again = recheck && typeof recheck.value === 'number' && start ? `Check again at ${plusMinutes(start, recheck.value)}, set by ${recheck.set_by}.` : ''
  return {
    chip: blank ? ATTENTION('Missing evidence') : stateChip(ubs.state),
    headline: blank ? "UBS hasn't answered. That is not a no." : 'UBS has answered',
    cards: [ubs, ...others].map((item) => brokerCard(item, item === ubs ? again : '')),
    notes: blank ? [{ label: 'WHY', text: 'Through a spreadsheet the blank becomes 0, which reads as “UBS refused”.' }] : [],
    inPlace: blank ? 'a blank is never read as zero.' : undefined,
  }
}

/** The setting a person chose, if anybody has: it has a value and a name beside it. */
export const settingNamed = (settings: Setting[] | null, key: string): Setting | undefined => settings?.find((s) => s.key === key && s.value !== null && s.set_by !== '')
