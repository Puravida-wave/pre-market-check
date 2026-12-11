import type { Draft, RunState } from '../../../shared/api/types'
import { decidedBy, firstSentence, roleWords } from '../../../shared/lib/format'
import { scrubPaths } from '../../../shared/lib/paths'
import { londonFinding, londonPassed, londonTitle, routedLine } from '../chapter6'
import { ATTENTION, GOOD, QUIET, numberWord } from '../shared'
import type { Cite } from '../types'
import type { FlowStep, LondonVisual, Statement } from './types'

/** "(alerts_check.csv:2)" or "(a.csv:2, b.csv:5)" anywhere in a statement: the sources the agent quoted. */
const SOURCES = /\s*\(((?:[\w./-]+\.\w+:\d+)(?:,\s*[\w./-]+\.\w+:\d+)*)\)/g

const count = (list: string[], one: string, many: string): string => `${numberWord(list.length)} ${list.length === 1 ? one : many}`

const citeOf = (ref: string): Cite => {
  const [file = '', line = '0'] = ref.split(':')
  return { text: `${file} · line ${line}`, open: { file, line: Number(line) } }
}

/** A statement of the agent's, split into its words and the files and lines it quoted. */
export function statementOf(kind: Statement['kind'], raw: string): Statement {
  const refs = [...raw.matchAll(SOURCES)].flatMap((m) => m[1]!.split(/,\s*/))
  const text = raw.replace(SOURCES, '').replace(/\s+([,.;])/g, '$1').trim()
  return { kind, text, sources: [...new Set(refs)].map(citeOf) }
}

function checkStep(run: RunState): FlowStep {
  const check = run.citation_check
  if (!check) return { actor: 'Code', label: 'Check every number', detail: 'Not run yet.', chip: QUIET('Not run') }
  const c = check.counts
  if (check.status === 'out_of_date' && londonPassed(run)) return { actor: 'Code', label: 'Check every number', detail: `The London finding passed: ${c.citations_checked ? `${c.citations_resolved} of ${c.citations_checked} quotes found in the files.` : 'every quote was found.'}`, chip: GOOD('Passed') }
  if (check.status === 'out_of_date') return { actor: 'Code', label: 'Check every number', detail: 'A setting changed after the agents wrote. Run the agents again.', chip: QUIET('Out of date') }
  if (check.ok) return { actor: 'Code', label: 'Check every number', detail: c.citations_checked ? `${c.citations_resolved} of ${c.citations_checked} quotes found in the files.` : 'Every quote was found.', chip: GOOD('Passed') }
  const said = check.failures[0]?.message ?? ''
  return { actor: 'Code', label: 'Check every number', detail: firstSentence(scrubPaths(said), 140).head || 'A number is not at its source.', chip: ATTENTION('Failed') }
}

function decisionStep(draft: Draft | undefined, roles: Record<string, { label: string }> | undefined): FlowStep {
  const d = draft?.decision
  if (!draft) return { actor: 'A person', label: 'Approve or reject, by name', detail: 'No draft yet.', chip: QUIET('No draft') }
  if (!d || d.standing !== 'current') return { actor: 'A person', label: 'Approve or reject, by name', detail: 'Read it in full, then decide.', chip: QUIET('Waiting for you') }
  return { actor: 'A person', label: 'Approve or reject, by name', detail: decidedBy(d.by, roleWords(d.role, roles), d.story_at), chip: d.decision === 'approved' ? GOOD('Approved') : ATTENTION('Rejected') }
}

/** The London finding as the agent drafted it, statement by statement with its sources, and who does what from the draft to the desk. */
export function londonVisual(run: RunState | null, roles?: Record<string, { label: string }>): LondonVisual | null {
  const finding = londonFinding(run)
  if (!run || !finding) return null
  const statements = [...(finding.facts ?? []).map((t) => statementOf('Fact', t)), ...(finding.hypotheses ?? []).map((t) => statementOf('Guess', t))]
  const draft = run.drafts.find((d) => d.owner === finding.owner) ?? run.drafts[0]
  const flow: FlowStep[] = [
    { actor: "Claude's lead agent", label: 'Draft, with file and line', detail: `${count(finding.facts ?? [], 'fact', 'facts')}, ${count(finding.hypotheses ?? [], 'guess', 'guesses')}`, chip: draft ? GOOD('Drafted') : QUIET('Not yet') },
    checkStep(run),
    { actor: 'Owners table', label: `Owner: ${finding.owner ?? 'the desk'}`, detail: routedLine(finding, run), chip: null },
    decisionStep(draft, roles),
  ]
  const facts = statements.filter((s) => s.kind === 'Fact').length
  const guesses = statements.length - facts
  const title = londonTitle(run, finding)
  return { kind: 'london', title, statements, flow, summary: `${title}: ${numberWord(facts)} facts, each with its file and line, and ${numberWord(guesses)} ${guesses === 1 ? 'guess' : 'guesses'} with none. ${flow.map((f) => `${f.actor}: ${f.label}${f.chip ? `, ${f.chip.label}` : ''}`).join('. ')}.` }
}
