import type { CheckItem, CitationCheck, Draft, Finding, OutOfDate, RunState, TechnicalFailure } from '../../shared/api/types'
import { capital, decidedBy, firstSentence, joinNatural, plural, roleWords } from '../../shared/lib/format'
import { scrubPaths } from '../../shared/lib/paths'
import { alertTitle, alertsOf } from './alerts'
import { cellOf, itemOf, rowOf } from './evidence'
import { ATTENTION, GOOD, QUIET, capitalNumber, numberWord } from './shared'
import type { Facts, Happened, ItemCard, Note, Result } from './types'

/** How the owners table words each route, in the phrase "sends ___ problems to". */
const ROUTE_WORDS: Record<string, string> = {
  feed_connectivity: 'market-data',
  market_access: 'market-access',
  borrow_broker_side: 'borrow',
  connection_broker_side: 'broker-connection',
  alpha_or_forecasting: 'alpha and forecast',
  t0_threshold_breach: 'threshold',
}

/** The finding about London's market data: the one that covers the London feed alert. */
export const londonFinding = (run: RunState | null): Finding | undefined =>
  run?.findings?.findings.find((f) => f.item_ids?.some((id) => /^5:XLON/.test(id))) ?? run?.findings?.findings.find((f) => /XLON|London/.test(f.title))

/** No failover today: the backup engine of the exchange is not live. */
function failoverLine(run: RunState, mic: string): string {
  const engines = run.checks.find((c) => c.check_id === '10')?.items ?? []
  const backup = engines.map((i) => rowOf(i, 'iota_engines.csv')).find((row) => cellOf(row, 'exchange_ids').split(';').includes(mic) && /backup/.test(cellOf(row, 'engine')) && cellOf(row, 'is_live').toLowerCase() === 'false')
  if (!backup) return ''
  const region = /^iota-([a-z]+)-backup$/.exec(cellOf(backup, 'engine'))?.[1]?.toUpperCase()
  return ` No failover today: the ${region ? `${region} ` : ''}backup engine isn't live.`
}

export function routedLine(finding: Finding, run: RunState): string {
  const first: CheckItem | undefined = itemOf(run, finding.item_ids?.[0] ?? '')
  const words = ROUTE_WORDS[finding.route ?? first?.route_hint ?? '']
  const to = finding.owner ?? first?.owner ?? 'the desk'
  return `Your owners table sends ${words ? `${words} problems` : 'this'} to ${to}.${failoverLine(run, 'XLON')}`
}

/** The finding in desk words: "London market data" from its alert, else its own title. */
export function londonTitle(run: RunState, finding: Finding): string {
  const alert = alertsOf(run).find((a) => finding.item_ids?.includes(a.item.item_id))
  return alert ? alertTitle(alert, run) : finding.title
}

/** The London finding as the agent wrote it: what it knows, each with its file and line, and what it only suspects. */
export function londonResult(facts: Facts, working: Result | null): Happened {
  const finding = londonFinding(facts.run)
  if (!finding || !facts.run) return working ?? { todo: 'The finding appears when the full run ends. Start it at the end of chapter 1.' }
  const known = finding.facts ?? []
  const guesses = finding.hypotheses ?? []
  return {
    chip: finding.state === 'completed' ? GOOD('Completed') : ATTENTION('Needs a person'),
    headline: `${londonTitle(facts.run, finding)}: ${numberWord(known.length)} ${known.length === 1 ? 'fact' : 'facts'}, ${numberWord(guesses.length)} ${guesses.length === 1 ? 'guess' : 'guesses'}`,
    cards: [],
    notes: [{ label: 'ROUTED', text: routedLine(finding, facts.run) }],
  }
}

/** What a draft that does not follow the draft format means for the person who reads it: a note, never a failure. */
function draftFormatNote(check: CitationCheck): Note[] {
  const n = check.draft_format.length
  return n ? [{ label: 'NOTE', text: `${n === 1 ? 'One draft does' : `${capitalNumber(n)} drafts do`} not follow the draft format. That is a note for whoever reads ${n === 1 ? 'it' : 'them'}, not a failure.` }] : []
}

/**
 * Whether the number check is out of date for other findings only: it found no failure, and the London finding is not one of the findings that are out of date.
 * Then the London finding passed, and its draft can be decided.
 */
export function londonPassed(run: RunState | null): boolean {
  const check = run?.citation_check
  const finding = londonFinding(run)
  if (!check?.out_of_date || check.status !== 'out_of_date' || check.failures.length > 0 || !finding) return false
  return !check.out_of_date.findings.some((f) => f.finding_id === finding.finding_id || f.item_ids.some((id) => finding.item_ids?.includes(id)))
}

/** The owners whose drafts carry something that is out of date: the drafts that wait for a new run of the agents. */
const owedOwners = (behind: OutOfDate): string[] => [...new Set([...behind.findings.flatMap((f) => f.owners), ...Object.values(behind.new_item_links).flatMap((link) => link.owners)])]

/** How much is out of date besides the London finding, in the server's words for why, and whose draft waits for a new run of the agents. */
function otherFindingsLine(behind: OutOfDate): string {
  const findings = behind.findings.length
  const items = behind.new_items.length
  const what = [findings ? `${findings} other finding${findings === 1 ? '' : 's'}` : '', items ? `${items} new item${items === 1 ? '' : 's'}` : ''].filter(Boolean)
  const owners = owedOwners(behind)
  const waits = owners.length ? `The draft${owners.length === 1 ? '' : 's'} to ${joinNatural(owners)} wait${owners.length === 1 ? 's' : ''}` : 'The draft that carries them waits'
  return `${capital(joinNatural(what))} ${findings + items === 1 ? 'is' : 'are'} out of date, because ${behind.settings.length ? behind.settings.join('; ') : 'a setting moved'}. ${waits} for a new run of the agents.`
}

/** What the quotes of the number check found, in the words of a pass. */
const quotesFound = (c: CitationCheck['counts']): string => (c.citations_checked ? `${c.citations_resolved} of ${c.citations_checked} quotes were found in the files.` : 'Every quote and number was found at its source.')

/** The London finding passed while other findings are out of date: a pass for what the agents wrote about London, and the others named as out of date. */
function londonPassedResult(check: CitationCheck, behind: OutOfDate): Happened {
  const touched: ItemCard[] = behind.findings.map((f) => ({ key: f.finding_id, chip: QUIET('Out of date'), title: `Finding ${f.finding_id}`, text: f.item_ids.length ? `About ${f.item_ids.join(', ')}.` : '', lines: f.problems }))
  return {
    chip: GOOD('Passed'),
    headline: 'The London finding passed the number check',
    detail: otherFindingsLine(behind),
    cards: [{ key: 'cite', chip: GOOD('Passed'), title: 'Number check', text: quotesFound(check.counts) }, ...touched].slice(0, 3),
    notes: [
      { label: 'NOTE', text: 'This is not a failure. Every number still matches its file. The agents wrote the other findings before the setting changed.' },
      { label: 'TRY', text: 'Run the agents again from the end of chapter 1. The checks then compare against the settings you have now.' },
    ],
  }
}

/** The number check's third result: a setting changed after the agents wrote, so the findings are older than the checks. Not a failure. */
function outOfDateResult(check: CitationCheck): Happened {
  const behind = check.out_of_date
  const moved: ItemCard[] = (behind?.settings ?? []).map((setting, i) => ({ key: `setting-${i}`, chip: QUIET('Changed'), title: 'A setting moved', text: `${capital(setting)}.` }))
  const touched: ItemCard[] = (behind?.findings ?? []).map((f) => ({ key: f.finding_id, chip: QUIET('Out of date'), title: `Finding ${f.finding_id}`, text: f.item_ids.length ? `About ${f.item_ids.join(', ')}.` : '', lines: f.problems }))
  return {
    chip: QUIET('Out of date'),
    headline: 'The findings are older than your settings',
    detail: behind?.sentence,
    cards: [...moved, ...touched].slice(0, 3),
    notes: [
      { label: 'NOTE', text: 'This is not a failure. Every number still matches its file. The agents wrote before the setting changed.' },
      { label: 'TRY', text: 'Run the agents again from the end of chapter 1. The checks then compare against the settings you have now.' },
    ],
  }
}

/** A finding that does not fit the format of its skill: the number check treats it as a technical failure. */
const technicalCard = (t: TechnicalFailure): ItemCard => ({
  key: `format-${t.finding_id}`, chip: ATTENTION('Technical failure'), title: `Finding ${t.finding_id}`,
  text: `It does not fit the format of its skill${t.skill ? ` (${t.skill.replace(/-/g, ' ')})` : ''}, so it counts as a technical failure, not as a finding.`,
  lines: t.problems.slice(0, 3).map((p) => scrubPaths(p)),
})

/** The number check: code reopened every file the findings cite. It passes, fails, or is out of date. */
export function numberCheckResult(run: RunState | null): Happened {
  const check = run?.citation_check
  if (!check) return { todo: 'Press Run the number check first.' }
  if (check.status === 'out_of_date') return londonPassed(run) && check.out_of_date ? londonPassedResult(check, check.out_of_date) : outOfDateResult(check)
  if (check.status === 'pass') {
    return { chip: GOOD('Passed'), headline: 'Every number was found at its source', cards: [{ key: 'cite', chip: GOOD('Passed'), title: 'Number check', text: quotesFound(check.counts) }], notes: draftFormatNote(check) }
  }
  const formats = check.technical_failures.map(technicalCard)
  // A finding that does not fit its format is also in the failures, under the rule "format": it is shown once, as what it is.
  const others = check.failures.filter((f) => f.rule !== 'format')
  const cards: ItemCard[] = [
    ...formats,
    ...others.map((f, i) => ({ key: `cite-${i}`, chip: ATTENTION('Failed'), title: 'Number check', text: firstSentence(scrubPaths(f.message), 180).head || 'A number is not at its source.', cite: f.where ? { text: f.where } : undefined })),
  ].slice(0, 3)
  const problems = formats.length + others.length
  return {
    chip: ATTENTION('Failed'),
    headline: `The number check found ${plural(problems || check.failures.length, 'problem')}`,
    cards,
    notes: [{ label: 'NOTE', text: 'Code reopened the file. Claude did not have to notice.' }, ...draftFormatNote(check)],
  }
}

/** How many drafts have a decision: none yet, some, or every one. */
function decidedLine(decided: number, total: number): string {
  if (decided === 0) return total === 1 ? 'The draft is not decided yet' : 'No draft is decided yet'
  if (decided === total) return total === 1 ? 'The draft is decided' : 'Every draft is decided'
  return `${capitalNumber(decided)} of ${numberWord(total)} drafts decided`
}

/** A draft nobody has decided that the server will not let a person approve yet: it carries something out of date, or the check failed. */
const isHeld = (d: Draft): boolean => d.decision === null && d.blocked.length > 0

/** Which drafts are held, and that the others can be decided: said once, from the drafts the server marks as held. */
function heldLine(drafts: Draft[]): string | undefined {
  const held = drafts.filter(isHeld)
  if (!held.length) return undefined
  const open = drafts.filter((d) => d.decision === null && !isHeld(d)).length
  const who = held.length === 1 ? `The draft to ${held[0]!.owner} is held` : `The drafts to ${joinNatural(held.map((d) => d.owner))} are held`
  return open ? `${who}. The other ${numberWord(open)} can be decided now.` : `${who}.`
}

/** The drafts a person decided, with their name and the time, and the ones still waiting: a held one says why, and one that can be decided says what else is out of date. */
export function decisionResult(run: RunState | null, roles: Record<string, { label: string }> | undefined): Happened {
  if (!run?.drafts.length) return { todo: 'The drafts appear when the full run ends.' }
  const decided = run.drafts.filter((d) => d.decision !== null)
  const named = decided.some((d) => d.decision!.by.trim() !== '')
  const cards: ItemCard[] = [...run.drafts].sort((a, b) => Number(isHeld(b)) - Number(isHeld(a))).slice(0, 3).map((d) => {
    const dec = d.decision
    const waiting = isHeld(d) ? d.blocked[0]! : d.out_of_date_note ?? 'Read it in full, then decide under your own name.'
    return {
      key: d.name,
      chip: !dec ? (isHeld(d) ? QUIET('Held') : QUIET('Waiting for you')) : dec.decision === 'approved' ? GOOD('Approved') : ATTENTION('Rejected'),
      title: `Draft to ${d.owner}`,
      text: dec ? `${dec.decision === 'approved' ? 'Approved' : 'Rejected'} by ${decidedBy(dec.by, roleWords(dec.role, roles), dec.story_at)}.${dec.note ? ` ${dec.note}` : ''}` : waiting,
      cite: dec ? { text: `decision record · ${decidedBy(dec.by, roleWords(dec.role, roles), dec.story_at)}` } : undefined,
    }
  })
  return {
    chip: decided.length === run.drafts.length ? GOOD('Done') : QUIET('Waiting for you'),
    headline: decidedLine(decided.length, run.drafts.length),
    detail: heldLine(run.drafts),
    cards,
    notes: [],
    inPlace: run.citation_check?.status === 'pass' && named ? 'every number is rechecked, and a named person decides.' : undefined,
  }
}
