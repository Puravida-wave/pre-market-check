import type { Pipeline, PipelineFile } from '../api/pipeline'

/** One input the run read, as the server sends it. */
export function aFile(file: Partial<PipelineFile> = {}): PipelineFile {
  return { file: 'trading_hours.csv', rows: 12, fingerprint: '3f9a1c7e5b20', read_as: 'snapshot', as_of: '07:45', ...file }
}

/** The pipeline of a day the checks ran for, with the files given. */
export function aPipeline(files: PipelineFile[] = [aFile()], pipeline: Partial<Pipeline> = {}): Pipeline {
  return {
    day: 'practice',
    one_line: 'Six steps for the checks, five for the agents, then the desk decides.',
    where: 'Step 12 of 13 waits for a person.',
    blocks: [],
    steps: [],
    totals: { items: 40, item_states: {}, flags: 3, checks: 18, needs_attention: 4, needs_agent_review: 2, files: files.length },
    history: [],
    files,
    ...pipeline,
  }
}

/** The pipeline of a day the checks did not run for. */
export function aPipelineWithNoRun(): Pipeline {
  return aPipeline([], { where: 'Nothing has run for this day yet.', totals: null })
}
