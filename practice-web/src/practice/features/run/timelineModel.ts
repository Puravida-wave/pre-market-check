import type { CheckItem, RunState, RunStep, StateId, Workflow, WorkflowStep } from '../../../shared/api/types'
import { joinNatural, plural } from '../../../shared/lib/format'
import { normaliseSteps } from '../../../shared/lib/steps'
import { STATE_LABEL } from '../../../shared/lib/states'

/** What each step is called on the desk, in plain words. The step's own name stays in the details. */
export const STEP_TITLE: Record<string, string> = {
  trigger: 'Start the run',
  context: 'Find which markets are open',
  load: 'Load the files',
  checks: 'Run the checks',
  classify: 'Give every result a state',
  findings: 'Gather the evidence',
  chief: "Hand the evidence to Claude's lead agent",
  investigate: 'Investigate what is open',
  correlate: 'Join related findings',
  drafts: 'Write the drafts',
  cite: 'Check every quote',
  judge: 'Mark the wording',
  approval: 'A person approves the words',
  hold_or_trade: 'A person decides hold or trade',
  recheck: 'Recheck with new evidence',
  remember: 'Remember what was decided',
}

export const title = (step: Pick<RunStep, 'key' | 'name'>): string => STEP_TITLE[step.key] ?? step.name

/** A phase of the run: a heading, and the steps under it. */
interface Phase {
  id: string
  title: string
  steps: number[]
}

/**
 * The three phases of the run, as workflow.json groups the steps. The timeline takes its phases from the workflow the server sends and keeps these for
 * a workflow that has not loaded, or whose phases do not name every step once: a step under no phase would not be listed at all.
 */
export const GROUPS: Phase[] = [
  { id: '1', title: 'Code finds what is wrong', steps: [1, 2, 3, 4, 5, 6] },
  { id: '2', title: 'The AI explains, code checks the AI', steps: [7, 8, 9, 10, 11, 12] },
  { id: '3', title: 'People decide, code remembers', steps: [13, 14, 15, 16] },
]

/** The phases the workflow names, when between them they hold every one of `numbers` exactly once. */
function phasesOf(workflow: Workflow | null, numbers: number[]): Phase[] {
  const served = (workflow?.blocks ?? []).map((b, i): Phase => ({ id: String(b.id ?? i + 1), title: b.name, steps: b.steps ?? [] }))
  const placed = served.flatMap((p) => p.steps)
  const whole = served.length > 0 && served.every((p) => typeof p.title === 'string' && p.title !== '') && placed.length === numbers.length && numbers.every((n) => placed.includes(n))
  return whole ? served : GROUPS
}

export interface TimelineRow extends RunStep {
  title: string
  /** What the step found, in one line. Empty until it has run. */
  result: string
  /** What the step is for, and how to run it, from workflow.json. */
  def: WorkflowStep | null
}

export interface TimelineGroup {
  id: string
  title: string
  rows: TimelineRow[]
}

export const FLAGGED: StateId[] = ['discrepancy', 'missing_evidence', 'technical_failure', 'known_explanation']

/** The items that ask a person to look. */
const flaggedItems = (run: RunState | null): CheckItem[] =>
  (run?.checks ?? []).flatMap((c) => c.items).filter((i) => FLAGGED.includes(i.state))

const MANY: Partial<Record<StateId, string>> = { discrepancy: 'discrepancies', known_explanation: 'known explanations', technical_failure: 'technical failures' }

/** "1 discrepancy and 2 missing evidence", or an empty text when nothing is flagged. */
export function flagSummary(run: RunState | null): string {
  const items = flaggedItems(run)
  return joinNatural(
    FLAGGED.map((s) => ({ s, n: items.filter((i) => i.state === s).length }))
      .filter(({ n }) => n > 0)
      .map(({ s, n }) => `${n} ${n === 1 ? STATE_LABEL[s] : MANY[s] ?? STATE_LABEL[s]}`),
  )
}

/** One line of what a step found, in desk words. Where the run does not hold the numbers, the server's own sentence. */
export function stepResult(step: RunStep, run: RunState | null): string {
  if (step.status === 'idle') return ''
  if (!run) return step.summary
  const items = run.checks.flatMap((c) => c.items)
  const findings = run.findings?.findings ?? []
  const cite = run.citation_check
  const decided = run.drafts.filter((d) => d.decision?.standing === 'current').length
  switch (step.key) {
    case 'context':
      return run.markets.length ? `${plural(run.markets.length, 'market')}, ${run.markets.filter((m) => m.phase === 'in_session').length} open now` : step.summary
    case 'load': {
      const files = run.totals?.files ?? run.run?.inputs?.length
      return files ? `${plural(files, 'file')} loaded as they arrived` : step.summary
    }
    case 'checks':
      return run.checks.length ? `${plural(run.checks.length, 'check')}, ${flagSummary(run) || 'nothing flagged'}` : step.summary
    case 'classify':
      return items.length ? `Code gave ${plural(items.length, 'item')} a state` : step.summary
    case 'findings':
      return run.checks.length ? `${plural(flaggedItems(run).length, 'item')} to look into, each with its file and line` : step.summary
    case 'chief':
      if (step.status === 'active') return 'The agents are reading the evidence'
      return findings.length ? `Claude's lead agent wrote ${plural(findings.length, 'finding')}` : step.summary
    case 'correlate':
      return findings.length ? `${plural(findings.length, 'finding')}${findings.every((f) => f.citations?.length) ? ', each with its file and line' : ''}` : step.summary
    case 'cite': {
      if (!cite) return step.summary
      if (cite.status === 'out_of_date') return step.summary
      const { citations_checked: checked, citations_resolved: resolved } = cite.counts
      const bad = cite.failures.length
      if (cite.ok) return `${resolved} of ${checked} quotes match their files`
      return `${bad ? `${bad === 1 ? '1 quote does not match its file' : `${bad} quotes do not match their files`}. ` : ''}Fix the findings and run the check again.`
    }
    case 'drafts':
      return run.drafts.length ? `${plural(run.drafts.length, 'draft')}, one per owner` : step.summary
    case 'approval':
      return run.drafts.length ? `${decided} of ${run.drafts.length} decided` : step.summary
    default:
      return step.summary
  }
}

/** The steps of a run, under the phases of the workflow, each with a plain title and a one-line result. */
export function buildTimeline(run: RunState | null, workflow: Workflow | null): TimelineGroup[] {
  const rows = normaliseSteps(workflow, run?.steps).map((step): TimelineRow => ({
    ...step,
    title: title(step),
    result: stepResult(step, run),
    def: workflow?.steps.find((s) => s.n === step.n) ?? null,
  }))
  return phasesOf(workflow, rows.map((r) => r.n)).map((p) => ({ id: p.id, title: p.title, rows: rows.filter((r) => p.steps.includes(r.n)) }))
}
