import type { CheckItem, RunState } from '../../../shared/api/types'
import { hhmm } from '../../../shared/lib/clock'
import { num } from '../../../shared/lib/format'
import { breakCard, restrictionCard, restrictionItem, tradeCard, baseName } from '../chapter4'
import { CHECK, cellOf, isOpen, itemsOf, numberIn, rowOf } from '../evidence'
import { stateChip } from '../shared'
import type { Cite } from '../types'
import type { InstructionCell, InstructionRow, InstructionsVisual, JoinedCard } from './types'

const lower = (text: string): string => text.charAt(0).toLowerCase() + text.slice(1)

/** The instruction as it was asked: what, and the state it is in. */
function instructionCell(item: CheckItem): InstructionCell {
  const row = rowOf(item, 'risk_instructions.csv')
  const value = numberIn(cellOf(rowOf(item, 'risk_instruction_changes.csv'), 'value'))
  const state = lower(cellOf(row, 'state'))
  const what = value === null ? cellOf(row, 'details') : `to ${num(value)}`
  return { title: cellOf(row, 'subject') || item.item_id.replace(/^[^:]+:/, ''), sub: [what, state].filter(Boolean).join(' · ') }
}

/** The change record: who approved it, or that it was rejected, or that nobody did. */
function changeCell(item: CheckItem): InstructionCell {
  const row = rowOf(item, 'risk_instruction_changes.csv')
  const by = cellOf(row, 'approvingUser')
  const asked = cellOf(row, 'requestingUser')
  const time = hhmm(cellOf(row, 'approvalTime'))
  if (cellOf(row, 'rejected').toLowerCase() === 'true') {
    const why = /rejected, (.+)$/i.exec(cellOf(rowOf(item, 'risk_instructions.csv'), 'details'))?.[1]
    return { title: `Rejected${time ? ` at ${time}` : ''}`, sub: why ?? (by ? `by ${by}` : '') }
  }
  if (!by) return { title: 'No approver', sub: 'the change stops here', stops: true }
  return { title: `Approved by ${by}`, sub: by === asked ? 'the person who asked' : 'not the person who asked' }
}

/** What is live this morning: the settings row, when it holds the value the change asked for. */
function liveCell(item: CheckItem): InstructionCell {
  const live = rowOf(item, 'risk_settings_check.csv')
  if (!live) return { title: 'Not in live settings', sub: '', missing: true }
  const wanted = cellOf(rowOf(item, 'risk_instruction_changes.csv'), 'value')
  const shown = numberIn(cellOf(live, 'value'))
  const there = shown === null ? cellOf(live, 'value') : num(shown)
  return cellOf(live, 'value') === wanted ? { title: `${there} is live`, sub: '' } : { title: `Still ${cellOf(live, 'value')}`, sub: 'correctly unchanged' }
}

function outcomeCell(item: CheckItem, run: RunState): InstructionRow['outcome'] {
  const chip = stateChip(item.state)
  const region = typeof item.scope === 'object' && item.scope !== null ? item.scope.region : undefined
  const market = run.markets.find((m) => m.region === region && m.open_utc)
  const sub = item.state === 'discrepancy' && market?.open_utc ? `fix before ${hhmm(market.open_utc)}` : ''
  return { title: chip.label, sub, chip }
}

function rowOfItem(item: CheckItem, run: RunState): InstructionRow {
  const change = changeCell(item)
  const live = liveCell(item)
  return { key: item.item_id, instruction: instructionCell(item), change, live, outcome: outcomeCell(item, run) }
}

/** The pieces of one name, and the findings that cite them. Null when no instruction is waiting for the open. */
function joinedCard(run: RunState): JoinedCard | null {
  const restriction = restrictionItem(run)
  if (!restriction) return null
  const ric = cellOf(rowOf(restriction, 'risk_instruction_changes.csv'), 'objectName')
  const position = itemsOf(run, CHECK.positions).find(isOpen)
  const trade = itemsOf(run, CHECK.trades).find(isOpen)
  const piece = (label: string, card: { text: string; cite?: Cite }) => ({ label, text: card.text, cite: card.cite })
  const lines = [
    piece('Restriction', restrictionCard(restriction, run)),
    ...(position ? [piece('Positions', breakCard(position))] : []),
    ...(trade ? [piece('Suggested trade', tradeCard(trade, ric))] : []),
  ]
  const all = run.findings?.findings ?? []
  const about = all.filter((f) => f.item_ids?.some((id) => id === restriction.item_id || id === position?.item_id))
  const together = all.some((f) => position && f.item_ids?.includes(restriction.item_id) && f.item_ids.includes(position.item_id))
  const sourcesOf = (citations: { file: string; line: number }[]): Cite[] => {
    const seen = new Set<string>()
    return citations.flatMap((c): Cite[] => {
      const key = `${c.file}:${c.line}`
      if (seen.has(key)) return []
      seen.add(key)
      return [{ text: `${c.file} · line ${c.line}`, open: { file: c.file, line: Number(c.line) } }]
    })
  }
  const name = baseName(ric) || 'The name'
  return { title: `${name}, twice`, name, lines, findings: about.map((f) => ({ title: f.title, sources: sourcesOf(f.citations ?? []) })), together }
}

/** Last night's instructions followed from the request, through the change record, into this morning's live settings, to the outcome. */
export function instructionsVisual(run: RunState | null): InstructionsVisual | null {
  const items = itemsOf(run, CHECK.instructions)
  if (!run?.run || !items.length) return null
  const rows = items.map((i) => rowOfItem(i, run))
  const stuck = rows.filter((r) => r.change.stops || r.live.missing)
  const summary = `${rows.length} instructions from last night. ${rows.map((r) => `${r.instruction.title}: ${r.change.title}, ${r.live.title}, ${r.outcome.title}`).join('. ')}.${stuck.length ? ` ${stuck.map((r) => r.instruction.title).join(' and ')} stops before it goes live.` : ''}`
  return { kind: 'instructions', rows, joined: joinedCard(run), summary }
}
