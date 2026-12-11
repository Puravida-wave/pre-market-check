import type { Check, CheckItem, RunState, StateId } from '../../../shared/api/types'
import { bigNumbers, num } from '../../../shared/lib/format'
import { FLAGGED } from './timelineModel'

// The items of the checks, in desk words. The engine's own line stays one click away: nothing here guesses what a code like qtg or bbg means.

export interface ListedItem {
  check: Check
  item: CheckItem
}

/** The ones a person looks at first: a check that could not run, then a discrepancy, then a missing answer. A known explanation comes after. */
const ORDER: StateId[] = ['technical_failure', 'discrepancy', 'missing_evidence', 'known_explanation']

/** Every item that asks a person to look, with the check it came from, in the order a person should look at them. */
export function flaggedWithChecks(run: RunState | null): ListedItem[] {
  const all = (run?.checks ?? []).flatMap((check) => check.items.filter((item) => FLAGGED.includes(item.state)).map((item) => ({ check, item })))
  return ORDER.flatMap((state) => all.filter((l) => l.item.state === state))
}

/** The thing the item is about, without the "3:" of its id: the bank, the market, the instrument or the signal. */
export function subjectOf(item: CheckItem): { name: string; region: string } {
  const scope = item.scope
  if (typeof scope === 'object' && scope !== null && scope.value) return { name: scope.value, region: scope.region ?? '' }
  return { name: item.item_id.replace(/^[^:]+:/, ''), region: '' }
}

const PHASE_WORDS: [RegExp, string][] = [[/\bpre_open\b/g, 'before the open'], [/\bin_session\b/g, 'open now'], [/\bpost_close\b/g, 'closed']]

/**
 * One readable sentence for an item. A borrow item of a known shape is told in full. Anything else keeps what the check observed,
 * with big numbers marked in thousands and the phases of a market in plain words.
 */
export function itemSentence(check: Pick<Check, 'check_id'>, item: CheckItem): string {
  const observed = item.observed.trim()
  if (check.check_id === '3') {
    const open = /^requested (\d+), approved is empty/.exec(observed)
    if (open) return `Asked ${num(Number(open[1]))}. No approved amount yet: ${subjectOf(item).name} has not answered.`
    const got = /^approved (\d+) of requested (\d+) \(ratio ([\d.]+)\)/.exec(observed)
    if (got) return `Asked ${num(Number(got[2]))}. Approved ${num(Number(got[1]))}, which is ${Number(got[3]).toFixed(2)} of what was asked.`
  }
  return PHASE_WORDS.reduce((text, [from, to]) => text.replace(from, to), bigNumbers(observed))
}

/** Where an item came from, each file and line once. */
export function sourcesOf(item: CheckItem): { file: string; line: number }[] {
  const seen = new Set<string>()
  return item.evidence.filter((e) => !seen.has(`${e.file}:${e.line}`) && seen.add(`${e.file}:${e.line}`)).map((e) => ({ file: e.file, line: e.line }))
}

/** What the code itself said about the item, line by line, for a developer. */
export function rawLines(item: CheckItem): string[] {
  const joined = Object.entries(item.ids).map(([kind, values]) => `${kind} ${values.join(', ')}`)
  return [
    `${item.state} ${item.item_id}`,
    item.observed,
    ...(item.expected ? [`expected: ${item.expected}`] : []),
    ...(item.rule ? [`rule: ${item.rule.name.replace(/_/g, ' ')}`] : []),
    ...(joined.length ? [`joined on: ${joined.join('; ')}`] : []),
    ...(item.evidence.length ? [item.evidence.map((e) => `${e.file}:${e.line}`).join(', ')] : []),
  ]
}
