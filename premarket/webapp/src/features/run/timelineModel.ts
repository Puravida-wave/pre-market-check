import type { CheckItem, RunState, RunStep, StateId, Workflow, WorkflowStep } from '../../api/types'
import { joinNatural, plural } from '../../lib/format'
import { normaliseSteps } from '../../lib/steps'
import { STATE_LABEL } from '../../lib/states'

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
  cite: 'Check every quote',
  drafts: 'Write the drafts',
  approval: 'A person decides',
  recheck: 'Recheck with new evidence',
}

export const title = (step: Pick<RunStep, 'key' | 'name'>): string => STEP_TITLE[step.key] ?? step.name

/** The three headings of the deck. The recheck comes last, under the person. */
export const GROUPS: { id: string; title: string; steps: number[] }[] = [
  { id: 'code', title: 'Code calculates', steps: [1, 2, 3, 4, 5, 6] },
  { id: 'agent', title: 'The agents investigate', steps: [7, 8, 9, 10, 11] },
  { id: 'person', title: 'A person decides', steps: [12, 13] },
]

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

/** The 13 steps of a run, under the three headings, each with a plain title and a one-line result. */
export function buildTimeline(run: RunState | null, workflow: Workflow | null): TimelineGroup[] {
  const rows = normaliseSteps(workflow, run?.steps).map((step): TimelineRow => ({
    ...step,
    title: title(step),
    result: stepResult(step, run),
    def: workflow?.steps.find((s) => s.n === step.n) ?? null,
  }))
  return GROUPS.map((g) => ({ id: g.id, title: g.title, rows: rows.filter((r) => g.steps.includes(r.n)) }))
}
