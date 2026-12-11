// The reads of the page, asked again the way a screen asks: through the query it hands the page's cache, with the day, the file or the page the
// recorded request named. The queries are the screens' own, so a screen that asks for something else asks for what no one recorded.
import type { FetchQueryOptions, QueryKey } from '@tanstack/react-query'
import { controlsQuery } from '../../api/controls'
import { liveQuery, type Held } from '../../api/live'
import { logsQuery } from '../../api/logs'
import { metaQuery } from '../../api/meta'
import { morningQuery } from '../../api/morning'
import { pipelineQuery } from '../../api/pipeline'
import { processesQuery, processQuery } from '../../api/processes'
import { schedulerQuery } from '../../api/scheduler'
import { versionQuery } from '../../api/version'
import { createQueryClient } from '../../app/queryClient'
import { boardQuery, overviewQuery } from '../../features/board/queries'
import { feedbackQuery } from '../../features/decisions/queries'
import { evalsQuery } from '../../features/evals/queries'
import { dayFileQuery } from '../../features/file/dayFile'
import { historyQuery } from '../../features/logs/queries'
import { agentsQuery } from '../../api/agents'
import { terminalQuery } from '../../features/terminal/queries'
import { dayInAddress, inAddress, processInAddress, type Ask } from './request'
import type { Api, ApiError } from './theirs'
import type { Recorded } from './recorded'

/** One read, by a cache of its own with the page's defaults: it is read once, and nothing of it is kept. */
async function read<Data, Key extends QueryKey>(options: FetchQueryOptions<Data, ApiError, Data, Key>): Promise<Data> {
  const cache = createQueryClient()
  try {
    return await cache.fetchQuery(options)
  } finally {
    cache.clear()
  }
}

/**
 * The live log, read as the page reads it: the first read of a day, or, when the recording names a cursor (`after`), the read that goes on from the lines
 * an earlier read gave, which the page holds. A cache of its own holds nothing of it afterwards.
 */
async function readLive(api: Api, one: Recorded): Promise<Held> {
  const day = inAddress(one, 'day')
  const after = new URLSearchParams(one.path.split('?')[1]).get('after')
  const options = liveQuery(api, day)
  const cache = createQueryClient()
  try {
    if (after !== null) cache.setQueryData(options.queryKey, { day, cursor: after, running: [], entries: [], problems: [] })
    return await cache.fetchQuery(options)
  } finally {
    cache.clear()
  }
}

export const READS: Readonly<Record<string, Ask>> = {
  'GET /api/meta': (api) => read(metaQuery(api)),
  'GET /api/version': (api, one) => read(versionQuery(api, inAddress(one, 'day'))),
  'GET /api/morning': (api, one) => read(morningQuery(api, inAddress(one, 'day'))),
  'GET /api/board': (api, one) => read(boardQuery(api, inAddress(one, 'day'))),
  'GET /api/overview': (api, one) => read(overviewQuery(api, inAddress(one, 'day'))),
  'GET /api/feedback': (api, one) => read(feedbackQuery(api, inAddress(one, 'day'))),
  'GET /api/logs': (api, one) => read(logsQuery(api, inAddress(one, 'day'))),
  'GET /api/live': readLive,
  'GET /api/history': (api, one) => read(historyQuery(api, inAddress(one, 'day'), Number(inAddress(one, 'page')))),
  'GET /api/agents': (api, one) => read(agentsQuery(api, inAddress(one, 'day'))),
  'GET /api/pipeline': (api, one) => read(pipelineQuery(api, inAddress(one, 'day'))),
  'GET /api/controls': (api, one) => read(controlsQuery(api, inAddress(one, 'day'))),
  'GET /api/evals': (api, one) => read(evalsQuery(api, inAddress(one, 'day'))),
  'GET /api/days/{day}/file': (api, one) => read(dayFileQuery(api, dayInAddress(one), inAddress(one, 'path'))),
  'GET /api/scheduler': (api) => read(schedulerQuery(api)),
  'GET /api/terminal': (api) => read(terminalQuery(api)),
  'GET /api/processes': (api, one) => read(processesQuery(api, inAddress(one, 'day'))),
  'GET /api/processes/{id}': (api, one) => read(processQuery(api, processInAddress(one))),
}
