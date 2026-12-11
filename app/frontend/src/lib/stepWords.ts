import type { StepStatus, StepWho } from '../api/pipeline'

/** Where a step stands, in the desk's words. The server's word is never shown raw and never replaced by a guess. */
export const STATUS_WORD: Record<StepStatus, string> = {
  idle: 'Not reached',
  done: 'Done',
  waiting: 'Waiting for a person',
  active: 'Working now',
  failed: 'Failed',
  out_of_date: 'Out of date',
}

/** Who does a step, as its mark says it on every screen alike. */
export const WHO_WORD: Record<StepWho, string> = { code: 'Code', agent: 'AI', person: 'Person' }

/** What each mark means, as the legend of the Run steps panel says it. */
export const WHO_MEANS: Record<StepWho, { title: string; means: string }> = {
  code: { title: 'Code · deterministic', means: 'Same input, same answer, every run. Tested.' },
  agent: { title: 'AI (Claude) · non-deterministic', means: 'Wording can vary, so code checks its numbers. It never sets a status, sends or approves.' },
  person: { title: 'A person', means: 'Decides, by name, on record.' },
}
