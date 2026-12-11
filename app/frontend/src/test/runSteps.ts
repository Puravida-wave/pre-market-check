import type { Pipeline, PipelineBlock, PipelineStep } from '../api/pipeline'
import { aFile, aPipeline } from './answers'

/** One step of the run, as the server sends it: its place in workflow.json, who does it, where it stands, and the words workflow.json gives it. */
export function aStep(step: Partial<PipelineStep> = {}): PipelineStep {
  return {
    n: 1,
    key: 'trigger',
    name: 'Start',
    who: 'code',
    block: 1,
    plain: 'The scheduler starts the run before each open, or a named person does.',
    status: 'done',
    summary: 'auto-phase run for practice, every market judged at 07:45 UTC',
    production: 'A scheduler entry per market, about 60 minutes before each open.',
    dies_without: 'It runs only when someone remembers to open it.',
    ...step,
  }
}

/** The three phases of workflow.json, as the server lists them. */
export const PHASES: PipelineBlock[] = [
  { id: 1, name: 'Code finds what is wrong', steps: [1, 2], message: 'No AI in this phase.' },
  { id: 2, name: 'The AI explains, code checks the AI', steps: [7, 8], message: 'The AI takes only what code flagged.' },
  { id: 3, name: 'People decide, code remembers', steps: [13, 15], message: 'A person approves the words.' },
]

/** The steps of those phases as the server writes them, a run that waits for a person at step 13. */
const STEPS: Partial<PipelineStep>[] = [
  {},
  { n: 2, key: 'context', name: 'Market clocks', summary: '4 markets: 3 pre-open, 1 post-close', plain: "Works out each market's phase on its own calendar." },
  {
    n: 7,
    key: 'chief',
    name: 'Lead agent',
    who: 'agent',
    block: 2,
    summary: 'The agent wrote findings.json.',
    plain: 'Takes only what code flagged, and picks a skill for each.',
  },
  {
    n: 8,
    key: 'investigate',
    name: 'Helpers investigate',
    who: 'agent',
    block: 2,
    summary: '21 open items went to 4 investigators.',
    plain: 'Read-only. Every fact with its row, guesses labelled.',
  },
  {
    n: 13,
    key: 'approval',
    name: 'Approve the words',
    who: 'person',
    block: 3,
    status: 'waiting',
    summary: '0 of 3 drafts decided by a person. 0 sent.',
    plain: 'AOMC approves or rejects, by name.',
    production: 'The desk approval step in the tool they already use.',
    dies_without: 'Nobody will let it near anything outward.',
  },
  {
    n: 15,
    key: 'recheck',
    name: 'Recheck',
    block: 3,
    status: 'idle',
    summary: '',
    plain: 'Late news reruns the checks.',
    production: null,
    dies_without: null,
  },
]

/** The steps of those phases. */
export const someSteps = (): PipelineStep[] => STEPS.map((step) => aStep(step))

/** A pipeline with the steps of a run in its three phases; `steps` and the rest are changed by what is given. */
export function aRunPipeline(pipeline: Partial<Pipeline> = {}): Pipeline {
  return aPipeline([aFile()], { where: 'Step 13 of 16 waits for a person.', blocks: PHASES, steps: someSteps(), ...pipeline })
}

/** The steps of a run of the agents that is at work: the Chief's step is the one working now. */
export function stepsWithAgentsAtWork(): PipelineStep[] {
  return someSteps().map((step) => (step.key === 'chief' ? { ...step, status: 'active', summary: '' } : step))
}

/** The pipeline of a run at work: a step of the agents is working now. */
export const atWork = (): Pipeline => aRunPipeline({ steps: stepsWithAgentsAtWork() })

/** Each step of workflow.json by its number: its key, its name, who does it, and what it found in a run that waits for a person at step 13. */
const WHOLE: readonly [number, string, string, PipelineStep['who'], PipelineStep['status'], string][] = [
  [1, 'trigger', 'Start', 'code', 'done', 'auto-phase run for practice, every market judged at 07:45 UTC'],
  [2, 'context', 'Market clocks', 'code', 'done', '4 markets: 3 pre-open, 1 post-close'],
  [3, 'load', 'Read the data', 'code', 'done', '22 files, 105 rows, identifiers kept as text'],
  [4, 'checks', 'Run the checks', 'code', 'done', '18 checks ran in code'],
  [5, 'classify', 'Give each item an outcome', 'code', 'done', '82 items: 46 completed, 8 discrepancy, 13 missing evidence'],
  [6, 'findings', 'Set each status', 'code', 'done', '23 flags with file and line, 5 candidate threads -> runs/practice/evidence.md'],
  [7, 'chief', 'Lead agent', 'agent', 'done', 'The agent wrote findings.json.'],
  [8, 'investigate', 'Helpers investigate', 'agent', 'done', '21 open items went to 4 investigators.'],
  [9, 'correlate', 'Link the findings', 'agent', 'done', '21 findings, from 5 candidate threads.'],
  [10, 'drafts', 'Draft the message', 'agent', 'done', '3 drafts, one per owner. Send is disabled.'],
  [11, 'cite', 'Number check', 'code', 'done', '0 of 0 citations hold.'],
  [12, 'judge', 'Judges', 'agent', 'idle', ''],
  [13, 'approval', 'Approve the words', 'person', 'waiting', '0 of 3 drafts decided by a person. 0 sent.'],
  [14, 'hold_or_trade', 'Hold or trade', 'person', 'waiting', '0 of 2 due markets decided by a person.'],
]

/** The steps 1 to 14 of workflow.json, each as the server words it for a run that waits for a person: the steps the fleet of the agents stands between. */
export const wholeSteps = (): PipelineStep[] => WHOLE.map(([n, key, name, who, status, summary]) => aStep({ n, key, name, who, status, summary }))

/** A pipeline that lists those steps, in the phases workflow.json gives them. */
export const aWholePipeline = (pipeline: Partial<Pipeline> = {}): Pipeline => aRunPipeline({
  steps: wholeSteps(),
  blocks: [
    { id: 1, name: 'Code finds what is wrong', steps: [1, 2, 3, 4, 5, 6], message: 'No AI in this phase.' },
    { id: 2, name: 'The AI explains, code checks the AI', steps: [7, 8, 9, 10, 11, 12], message: 'The AI takes only what code flagged.' },
    { id: 3, name: 'People decide, code remembers', steps: [13, 14], message: 'A person approves the words.' },
  ],
  ...pipeline,
})
