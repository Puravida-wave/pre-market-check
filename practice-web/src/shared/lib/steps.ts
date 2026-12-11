import type { RunStep, StepStatus, Who, Workflow, WorkflowStep } from '../api/types'

export const STATUS_LABEL: Record<StepStatus, string> = {
  idle: 'Not started',
  active: 'Running',
  done: 'Done',
  waiting: 'Waiting for a person',
  failed: 'Failed',
  out_of_date: 'Out of date',
}

export const WHO_LABEL: Record<Who, string> = { code: 'Code', agent: 'Agents', person: 'Person' }
export const WHO_DOES: Record<Who, string> = {
  code: 'Code does this step. No AI is involved.',
  agent: 'The agents do this step. They can read, but they cannot write files or send anything.',
  person: 'A person does this step. The agents cannot.',
}

function isStepStatus(value: unknown): value is StepStatus {
  return value === 'idle' || value === 'done' || value === 'active' || value === 'waiting' || value === 'failed' || value === 'out_of_date'
}

/** The steps of a run, as workflow.json numbers them: what a screen counts on before the workflow has loaded. */
export const STEP_COUNT = 16

/** One row for each step of the workflow, 16 before it has loaded. A step the server did not report is idle. */
export function normaliseSteps(workflow: Workflow | null, reported: RunStep[] | null | undefined): RunStep[] {
  const byN = new Map((reported ?? []).map((s) => [s.n, s]))
  const defs: WorkflowStep[] = workflow?.steps ?? []
  const numbers = defs.length ? defs.map((d) => d.n) : Array.from({ length: STEP_COUNT }, (_, i) => i + 1)
  const steps = numbers.map((n) => {
    const def = defs.find((d) => d.n === n)
    const got = byN.get(n)
    return {
      n,
      key: got?.key ?? def?.key ?? String(n),
      name: got?.name ?? def?.name ?? `Step ${n}`,
      who: got?.who ?? def?.who ?? 'code',
      status: got && isStepStatus(got.status) ? got.status : 'idle',
      summary: got?.summary ?? '',
      ...(got?.validation && typeof got.validation.check === 'string' ? { validation: { check: got.validation.check, ok: got.validation.ok === true, detail: typeof got.validation.detail === 'string' ? got.validation.detail : '' } } : {}),
    }
  })
  // The recheck looks again with new evidence, which only comes once a person has decided. Until then it has not started, whatever the server says.
  const decided = steps.find((s) => s.key === 'approval')?.status === 'done'
  return steps.map((s) => (s.key === 'recheck' && !decided && s.status !== 'idle' ? { ...s, status: 'idle' as const } : s))
}

export interface ExecLine {
  tone: 'idle' | 'run' | 'wait' | 'fail' | 'done'
  text: string
}

/** The one line under the canvas that says where the run is. */
export function execLine(steps: RunStep[], hasRun: boolean): ExecLine {
  if (!hasRun) return { tone: 'idle', text: 'No run yet for this day' }
  const failed = steps.find((s) => s.status === 'failed')
  if (failed) return { tone: 'fail', text: `Stopped at ${failed.name.toLowerCase()}` }
  const active = steps.find((s) => s.status === 'active')
  if (active) return { tone: 'run', text: `Running step ${active.n}, ${active.name.toLowerCase()}` }
  const stale = steps.find((s) => s.status === 'out_of_date')
  if (stale) return { tone: 'wait', text: `${stale.name} is out of date: a setting changed after the agents wrote. Run the agents again` }
  const waiting = steps.find((s) => s.status === 'waiting')
  if (waiting) return { tone: 'wait', text: `Step ${waiting.n} is waiting for a person to decide` }
  const next = steps.find((s) => s.status !== 'done')
  if (!next) return { tone: 'done', text: 'The run is complete' }
  const finished = next.n === 2 ? 'Step 1 is done' : next.n === 1 ? 'Nothing is done yet' : `Steps 1 to ${next.n - 1} are done`
  return { tone: 'idle', text: `${finished}. Next is step ${next.n}, ${next.name.toLowerCase()}` }
}

/** `<scenario>` in a command or path from workflow.json becomes the day's name. */
export function fillScenario(text: string, scenario: string | null): string {
  return text.replace(/<scenario>/g, scenario ?? '<day>')
}
