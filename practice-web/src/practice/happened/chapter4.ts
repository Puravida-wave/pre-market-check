import type { CheckItem, RunState } from '../../shared/api/types'
import { hhmm } from '../../shared/lib/clock'
import { capital, num } from '../../shared/lib/format'
import { CHECK, cellOf, isOpen, itemsOf, numberIn, rowOf } from './evidence'
import { cityOf } from './markets'
import { ATTENTION, GOOD, capitalNumber, citeOfItem } from './shared'
import type { Happened, ItemCard } from './types'

/** The four helpers of the agent, whose files are read through the server. */
export const HELPER_NAMES = ['systems-connectivity', 'prices-positions', 'risk-changes', 'forecasts-alphas']

export const helperPath = (name: string): string => `.claude/agents/${name}.md`

/** A helper's file as the server gave it: its lines, or null when the server would not give them. */
export interface HelperFile {
  name: string
  lines: string[] | null
}

/** What a helper may use and cannot: reading and searching only. Anything else could change a file or run a command. */
const READ_ONLY = new Set(['Read', 'Grep', 'Glob'])

/** One value of the front matter of a helper's file, such as `tools` or `description`. */
function frontMatter(lines: string[], key: string): string | null {
  if (lines[0]?.trim() !== '---') return null
  for (const line of lines.slice(1)) {
    if (line.trim() === '---') return null
    const m = new RegExp(`^${key}:\\s*(.*)$`).exec(line)
    if (m) return m[1]!.trim()
  }
  return null
}

/** The area a helper covers, in the words of its description without the check numbers: "Close prices, positions, suggested manual trades and borrow". */
function areaOf(description: string | null): string {
  const text = (description ?? '').replace(/^Read-only investigator for pre-market items on\s+/i, '').replace(/\s*\([^)]*\)/g, '').replace(/\.\s*Use when.*$/i, '').trim()
  return text ? capital(text) : 'Its area is not described in its file'
}

interface Reading {
  name: string
  area: string
  tools: string[] | null
  unread: boolean
}

function readingOf(file: HelperFile): Reading {
  if (!file.lines) return { name: file.name, area: 'Its file could not be read', tools: null, unread: true }
  const tools = frontMatter(file.lines, 'tools')
  return { name: file.name, area: areaOf(frontMatter(file.lines, 'description')), tools: tools ? tools.split(',').map((t) => t.trim()).filter(Boolean) : null, unread: false }
}

/** Whether the tools line lets a helper only read. A helper with no tools line is not ready, and one with another tool could change a file. */
const readsOnly = (tools: string[] | null): boolean => tools !== null && tools.length > 0 && tools.every((t) => READ_ONLY.has(t))

function helperCard(r: Reading): ItemCard {
  const ok = readsOnly(r.tools)
  const chip = r.unread ? ATTENTION('Not read') : ok ? GOOD('Read only') : r.tools ? ATTENTION('Can change things') : ATTENTION('No tools line')
  const line = r.unread ? 'The server would not give this file.' : r.tools ? `Tools: ${r.tools.join(', ')}` : 'Tools: none set yet'
  return { key: r.name, chip, title: r.name, text: r.area, lines: [line], cite: { text: helperPath(r.name) } }
}

/** After Improve a helper's brief: the file of the helper a person improves, what it holds now, and that a new brief is for the next run. */
export function helperBriefResult(helpers: HelperFile[] | null): Happened {
  if (!helpers) return { todo: "Reading the helpers' files." }
  const file = helpers.find((h) => h.name === 'prices-positions')
  if (!file?.lines) return { chip: ATTENTION('Not read'), headline: 'The server would not give this file', cards: [], notes: [] }
  const reading = readingOf(file)
  const brief = file.lines.filter((l) => l.trim() !== '').length
  return {
    chip: GOOD('Read only'),
    headline: `The prices-positions helper has a brief of ${brief} lines`,
    cards: [{ ...helperCard(reading), text: reading.area, lines: [reading.tools ? `Tools: ${reading.tools.join(', ')}` : 'Tools: none set yet', `Brief: ${brief} lines`] }],
    notes: [{ label: 'NOTE', text: 'A new brief is used from the next run. The run in the background keeps the one it started with.' }],
  }
}

/** The four helpers, each with its area and its real tools line, read from its file. Null while the files are being read. */
export function helpersResult(helpers: HelperFile[] | null): Happened {
  if (!helpers) return { todo: 'Reading the four helpers\' files.' }
  const readings = helpers.map(readingOf)
  const safe = readings.filter((r) => readsOnly(r.tools)).length
  const all = safe === readings.length && readings.length > 0
  return {
    chip: all ? GOOD('Read only') : ATTENTION('Needs a person'),
    headline: all ? 'Every helper can only read' : `${safe} of ${readings.length} helpers can only read`,
    detail: all ? undefined : 'A helper with another tool could change a file, and one with no tools line is not ready. Ask the facilitator.',
    cards: readings.map(helperCard),
    notes: all ? [{ label: 'NOTE', text: 'None of them can write a file, run a command or approve anything. That is why they can work on their own.' }] : [],
  }
}

/** What to say about the findings while they have not appeared. */
const ENDED_NOTE = {
  running: 'The findings appear when the run ends.',
  failed: 'The agents stopped, so the findings have not appeared. See the full run at the end of chapter 1.',
}

/** The security a name is about, without its exchange: AAPL from AAPL.OQ. */
export const baseName = (ric: string): string => ric.split('.')[0] ?? ric

const figure = (value: number | null): string => (value === null ? 'no figure' : num(value))

export const restrictionItem = (run: RunState): CheckItem | undefined =>
  itemsOf(run, CHECK.instructions).find((i) => isOpen(i) && cellOf(rowOf(i, 'risk_instructions.csv'), 'typ') === 'Restriction')

export function restrictionCard(item: CheckItem, run: RunState): ItemCard {
  const ric = cellOf(rowOf(item, 'risk_instruction_changes.csv'), 'objectName')
  const region = typeof item.scope === 'object' && item.scope !== null ? item.scope.region : undefined
  const market = run.markets.find((m) => m.region === region && m.open_utc)
  const before = market?.mic ? ` before ${cityOf(market.mic)} opens at ${hhmm(market.open_utc)}` : ''
  return {
    key: item.item_id, chip: ATTENTION('Discrepancy'), title: `${baseName(ric) || 'The instruction'}: restriction not live`,
    text: `${ric || 'The name'} should be restricted${before}. The change has no approver and is not in the live settings.`, cite: citeOfItem(item, 'risk_instruction_changes.csv'),
  }
}

export function breakCard(item: CheckItem): ItemCard {
  const epsilon = numberIn(cellOf(rowOf(item, 'position_epsilon.csv'), 'epsilonPosition'))
  const extractor = numberIn(cellOf(rowOf(item, 'position_extractor.csv'), 'extractorPosition'))
  const bookings = numberIn(cellOf(rowOf(item, 'position_bookings.csv'), 'backOfficePosition'))
  const notional = /break notional USD ([\d,]+)/.exec(item.observed)?.[1]
  const others = extractor === bookings ? `Extractor and bookings ${figure(extractor)}.` : `Extractor ${figure(extractor)}. Bookings ${figure(bookings)}.`
  const about = notional ? ` About $${num(Math.round(Number(notional.replace(/,/g, '')) / 1000) * 1000)}.` : ''
  return {
    key: item.item_id, chip: ATTENTION('Discrepancy'), title: `${baseName(item.item_id.replace(/^[^:]+:/, ''))}: position break`,
    text: `Epsilon ${figure(epsilon)}. ${others}${about}`, cite: citeOfItem(item, 'position_epsilon.csv'),
  }
}

export function tradeCard(item: CheckItem, restricted: string): ItemCard {
  const row = rowOf(item, 'manual_trades_check.csv')
  const size = numberIn(cellOf(row, 'q'))
  const side = cellOf(row, 'side').toLowerCase() || 'trade'
  const inName = restricted !== '' && cellOf(row, 'ric') === restricted ? ' in a name that should be restricted' : ''
  return {
    key: item.item_id, chip: ATTENTION('Discrepancy'), title: 'Suggested trade',
    text: `A ${size === null ? '' : `${num(size)}-share `}${side} is suggested${inName}. A person decides.`, cite: citeOfItem(item, 'manual_trades_check.csv'),
  }
}

/** The flags the system is investigating, from the checks, each with its file and line. */
/** `ended` says the run ended early, because it failed or because the agent stage is off or over its limit: the findings will not appear until it runs again. */
export function flagsResult(run: RunState | null, ended: 'failed' | 'stage' | null = null, stage = ''): Happened {
  if (!run?.run || !run.checks.length) return { todo: "Run the system's check first, or press Start." }
  const restriction = restrictionItem(run)
  const restricted = cellOf(rowOf(restriction, 'risk_instruction_changes.csv'), 'objectName')
  const position = itemsOf(run, CHECK.positions).find(isOpen)
  const trade = itemsOf(run, CHECK.trades).find(isOpen)
  const cards = [restriction && restrictionCard(restriction, run), position && breakCard(position), trade && tradeCard(trade, restricted)].filter((c): c is ItemCard => Boolean(c))
  if (!cards.length) return { chip: GOOD('Completed'), headline: 'The checks flagged nothing to investigate', cards: [], notes: [] }
  const findings = run.findings?.findings ?? []
  const joined = findings.find((f) => restriction && position && f.item_ids?.includes(restriction.item_id) && f.item_ids.includes(position.item_id))
  // The name shows up in the findings that cite its pieces. One finding that joins them is a result; two, each with its sources, is what a run usually gives.
  const about = findings.filter((f) => f.item_ids?.some((id) => id === restriction?.item_id || id === position?.item_id))
  const name = baseName(restricted) || 'The name'
  return {
    chip: ATTENTION('Needs a person'),
    headline: `${capitalNumber(cards.length)} ${cards.length === 1 ? 'flag' : 'flags'} the system is investigating`,
    cards,
    notes: joined
      ? [{ label: 'JOINED', text: `Claude's lead agent joined the restriction and the position break into one finding: ${joined.title}` }]
      : about.length >= 2
        ? [{ label: 'NOTE', text: `${name} shows up in ${about.length === 2 ? 'both' : `all ${about.length}`} findings, each with its sources.` }]
        : [{ label: 'NOTE', text: ended === 'stage' ? stage : ENDED_NOTE[ended ?? 'running'] }],
  }
}
