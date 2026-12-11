import { screen } from '@testing-library/react'
import type { Agents } from '../../../api/agents'
import type { Logs } from '../../../api/logs'
import type { Pipeline } from '../../../api/pipeline'
import { anAgents } from '../../../test/agents'
import { aLogs } from '../../../test/logRows'
import { aRunPipeline } from '../../../test/runSteps'
import { openApp } from '../../../test/open'

/** The sentence the pipeline of the sample day starts the screen with. */
export const WHERE = 'Step 13 of 16 waits for a person.'

type Answers = NonNullable<Parameters<typeof openApp>[0]>['answers']
interface Options {
  pipeline?: Pipeline
  agents?: Agents
  logs?: Logs
  /** Answers that take the place of the fixtures' own, or that the fixtures do not give. */
  answers?: Answers
  hash?: string
  search?: string
  /** Do not wait for the first sentence: the test is about a screen that does not get one. */
  wait?: boolean
}

/**
 * The Run screen over a server that answers the pipeline (a run that waits for a person), the team, the log, and what the bar reads, as the fixtures
 * have them, unless a test changes one. It waits for the screen's first sentence.
 */
export async function showing({ pipeline = aRunPipeline(), agents = anAgents(), logs = aLogs(), answers, hash = '/run', search, wait = true }: Options = {}) {
  const page = openApp({
    hash,
    search,
    answers: {
      'GET /api/pipeline': { json: pipeline },
      'GET /api/agents': { json: agents },
      'GET /api/logs': { json: logs },
      ...answers,
    },
  })
  if (wait) await screen.findByText(pipeline.where)
  return page
}
