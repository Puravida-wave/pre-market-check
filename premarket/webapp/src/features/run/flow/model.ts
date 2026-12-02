import type { Draft, RunState, StateId, StepStatus, StepValidation, Who, Workflow } from '../../../api/types'
import { OPEN_STATES, STATE_ORDER } from '../../../lib/states'
import { execLine, normaliseSteps, type ExecLine } from '../../../lib/steps'
import { STEP_TITLE } from '../timelineModel'

/** What each step is, as slide 06 draws it: who does it, with which component, and by which method. One set of tags across the app. */
const BASE: Record<string, { tag: string; method: string }> = {
  trigger: { tag: 'Code · Scheduler', method: 'cron scheduler' },
  context: { tag: 'Code · Calendar', method: 'calendar lookup' },
  load: { tag: 'Code · Validation', method: 'typed schema' },
  checks: { tag: 'Code · Rule checks', method: 'pure functions' },
  classify: { tag: 'Code · Classifier', method: 'ordered rules' },
  findings: { tag: 'Code · Evidence', method: 'JSON records' },
  chief: { tag: 'Agent · Orchestrator', method: 'Agent SDK' },
  correlate: { tag: 'Code + Agent · Join', method: 'key join' },
  cite: { tag: 'Code · Verifier', method: 're-read source' },
  drafts: { tag: 'Agent · Drafter', method: 'routing table' },
  approval: { tag: 'Person · Approver', method: 'approval queue' },
  recheck: { tag: 'Code · Re-run', method: 'fingerprint diff' },
}

/** The four read-only specialists of step 8, each a subagent that can read and search and nothing else. */
const SPECIALISTS = [
  { id: 'systems', title: 'Systems and connectivity' },
  { id: 'positions', title: 'Prices and positions' },
  { id: 'risk', title: 'Risk and changes' },
  { id: 'forecasts', title: 'Forecasts and alphas' },
]

export interface FlowNode {
  id: string
  /** The step of workflow.json this node stands for. The judge is not a step, and has none. */
  step: number | null
  title: string
  who: Who
  /** "who · component": Code · Scheduler. */
  tag: string
  method: string
  status: StepStatus
  /** What the step found, in a few words. Empty until it has run. */
  sub: string
  validation: StepValidation | null
}

export interface StatsCard {
  head: string
  runWord: string
  big: { n: string; word: string; small: string } | null
  checks: { id: string; state: StateId }[]
  legend: { state: StateId; count: number }[]
  /** "22 files → 27 flags → 3 findings → 0 sent". A count that is not there yet says pending. */
  flow: string
}

export interface FlowModel {
  hasRun: boolean
  /** Steps 1 to 6: Code. */
  code: FlowNode[]
  /** Steps 7 to 11 and the judge: the agents, with the guard around them. */
  lead: FlowNode | null
  helpers: FlowNode[]
  agents: FlowNode[]
  /** Steps 12 and 13: the person who decides, and the recheck that follows. */
  person: FlowNode[]
  card: StatsCard
  exec: ExecLine
  aria: string
}

const PHASE_WORD: Record<string, string> = { auto: 'auto-phase', 'pre-open': 'pre-open', 'post-open': 'post-open' }

function countBy<T>(list: T[], key: (t: T) => string): Record<string, number> {
  const out: Record<string, number> = {}
  for (const item of list) out[key(item)] = (out[key(item)] ?? 0) + 1
  return out
}

const decided = (drafts: Draft[]): number => drafts.filter((d) => d.decision && d.decision.standing === 'current').length

/** Everything the flow draws, worked out from the run, so that two screens never disagree about a count. */
export function buildFlowModel(run: RunState | null, workflow: Workflow | null, fileCount: number | null): FlowModel {
  const steps = normaliseSteps(workflow, run?.steps)
  const hasRun = Boolean(run?.run) || steps.some((s) => s.status !== 'idle')
  const checks = run?.checks ?? []
  const items = checks.flatMap((c) => c.items)
  const markets = run?.markets ?? []
  const states = countBy(items, (i) => i.state)
  const open = OPEN_STATES.reduce((n, s) => n + (states[s] ?? 0), 0)
  const flags = open + (states.known_explanation ?? 0)
  const files = run?.canvas?.totals?.files ?? fileCount ?? run?.run?.inputs?.length ?? null
  const findings = run?.findings?.findings ?? null
  const counts = run?.citation_check?.counts
  const drafts = run?.drafts ?? []
  const sent = run?.canvas?.totals?.sent ?? 0
  const phase = run?.run?.phase ?? 'auto'

  const live: Record<string, string> = {
    trigger: hasRun ? `${PHASE_WORD[phase] ?? phase} run` : '',
    context: markets.length ? `${markets.length} markets` : '',
    load: files !== null && hasRun ? `${files} files` : '',
    checks: checks.length ? `${checks.length} checks` : '',
    classify: items.length ? `${items.length} items, each with a state` : '',
    findings: checks.length ? `${flags} flags` : '',
    chief: '',
    correlate: findings ? `${findings.length} findings` : run?.threads.length ? `${run.threads.length} threads` : '',
    cite: run?.citation_check?.status === 'out_of_date' ? 'out of date: run the agents again' : counts ? `${counts.citations_resolved} of ${counts.citations_checked} quotes found` : '',
    drafts: drafts.length ? `${drafts.length} drafts` : '',
    approval: drafts.length ? `${decided(drafts)} of ${drafts.length} decided` : '',
    recheck: '',
  }
  const stepNode = (key: string): FlowNode | null => {
    const step = steps.find((s) => s.key === key)
    const base = BASE[key]
    if (!step || !base) return null
    return { id: key, step: step.n, title: STEP_TITLE[key] ?? step.name, who: key === 'cite' ? 'code' : step.who, tag: base.tag, method: base.method, status: step.status, sub: live[key] ?? '', validation: step.validation ?? null }
  }
  const nodes = (keys: string[]): FlowNode[] => keys.flatMap((k) => stepNode(k) ?? [])

  const investigate = steps.find((s) => s.key === 'investigate')
  const helpers: FlowNode[] = SPECIALISTS.map((s) => ({
    id: s.id, step: investigate?.n ?? null, title: s.title, who: 'agent', tag: 'Agent · Subagent', method: 'read-only: Read, Grep, Glob',
    status: investigate?.status ?? 'idle', sub: findings ? `${open} open items between them` : '', validation: investigate?.validation ?? null,
  }))
  // The judge holds wording, never findings. It is not a step of the run, so it has no step of its own: it has marked the drafts or it has not.
  const judge: FlowNode = { id: 'judge', step: null, title: 'Mark the wording', who: 'agent', tag: 'Agent · Judge', method: 'rubric scoring', status: run?.judge ? 'done' : 'idle', sub: run?.judge ? 'wording only, never findings' : '', validation: null }

  const regions: string[] = []
  for (const m of markets) if (m.region && !regions.includes(m.region)) regions.push(m.region)
  const head = run?.canvas?.cardHead || (markets.length ? `${regions.join(' / ')} · ${markets.filter((m) => m.phase === 'pre_open').length} pre-open · ${markets.filter((m) => m.phase === 'in_session').length} open` : 'no markets yet')
  const exec = execLine(steps, hasRun)
  const runWord = !hasRun ? '' : exec.tone === 'run' ? 'running' : exec.tone === 'wait' ? 'waiting for you' : exec.tone === 'fail' ? 'stopped' : exec.tone === 'done' ? 'complete' : 'ready'
  let big: StatsCard['big'] = null
  if (drafts.length) big = { n: String(drafts.length), word: drafts.length === 1 ? 'draft' : 'drafts', small: `${drafts.filter((d) => d.decision?.decision === 'approved' && d.decision.standing === 'current').length} approved · ${sent} sent · ${decided(drafts) === drafts.length ? 'decided by a person' : 'waiting for you'}` }
  else if (findings) big = { n: String(findings.length), word: findings.length === 1 ? 'finding' : 'findings', small: counts ? `${counts.citations_resolved} quotes found in their files` : 'number check not run yet' }
  else if (checks.length) big = { n: String(flags), word: flags === 1 ? 'flag' : 'flags', small: `flagged items: ${states.discrepancy ?? 0} discrepancy · ${states.missing_evidence ?? 0} missing evidence · ${states.known_explanation ?? 0} explained` }
  const served = run?.canvas?.flow
  const flow = served ? served.replace(/\?/g, 'pending') : checks.length ? `${files ?? 'pending'} files → ${flags} flags → ${findings ? `${findings.length} findings` : 'findings pending'} → ${sent} sent` : ''
  const card: StatsCard = {
    head, runWord, big, checks: checks.map((c) => ({ id: c.check_id, state: c.state })),
    legend: STATE_ORDER.map((state) => ({ state, count: checks.filter((c) => c.state === state).length })).filter((l) => l.count > 0),
    flow,
  }

  return {
    hasRun,
    code: nodes(['trigger', 'context', 'load', 'checks', 'classify', 'findings']),
    lead: stepNode('chief'),
    helpers,
    agents: [...nodes(['correlate', 'cite', 'drafts']), judge],
    person: nodes(['approval', 'recheck']),
    card,
    exec,
    aria: `The run: ${steps.filter((s) => s.status === 'done').length} of ${steps.length} steps done.`,
  }
}
