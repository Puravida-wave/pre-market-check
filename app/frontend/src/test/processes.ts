// What GET /processes and GET /processes/{id} answer, key for key as the server sends them (api/schema.d.ts: Process, ProcessDetail, ProcessStep, Processes).
// A test changes a part with a patch.
import type { Process, ProcessDetail, Processes } from '../api/processes'

/** A process that is done: the checks of the practice day, which ran for 4 seconds. */
export const aProcess = (process: Partial<Process> = {}): Process => ({
  id: 'p1',
  kind: 'checks',
  title: 'Run the checks',
  day: 'practice',
  by: 'Ana Ruiz',
  started_at: '2026-11-04T07:50:00Z',
  ended_at: '2026-11-04T07:50:04Z',
  seconds: 4,
  state: 'done',
  sentence: 'The checks ran, steps 1 to 6.',
  steps: null,
  output_tail: [],
  truncated: false,
  ...process,
})

/** A process that runs now: it has run for 3 seconds and has not ended. */
export const aRunningProcess = (process: Partial<Process> = {}): Process => aProcess({
  ended_at: null,
  seconds: 3,
  state: 'running',
  sentence: 'Step 3 of 6 is running: Read the data.',
  ...process,
})

/** The answer of GET /processes. */
export const aProcessList = (processes: Process[] = [], problems: Processes['problems'] = []): Processes => ({ processes, problems })

/** The answer of GET /processes/{id}: the process and everything it printed. */
export const aProcessDetail = (process: Partial<ProcessDetail> = {}): ProcessDetail => ({ ...aProcess(), output: '', ...process })

/** The six steps of the checks, the first `done` ones done with their line, the next running, the rest waiting. */
export const checksSteps = (done: number): NonNullable<Process['steps']> => [
  'Read the data', 'Read the context', 'Check the clocks', 'Check the evidence', 'Compare the sources', 'Write the record',
].map((name, at) => ({
  n: at + 1,
  name,
  state: at < done ? 'done' : at === done ? 'running' : 'waiting',
  summary: at < done ? `${name}: ${at + 1} of 6 read.` : null,
}))
