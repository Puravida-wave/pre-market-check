import { useQuery } from '@tanstack/react-query'
import { useReadAlong } from '../../api/follow'
import { useApi } from '../../api/context'
import { logsQuery } from '../../api/logs'
import { agentsWorking, pipelineQuery } from '../../api/pipeline'
import { whileOn } from '../../api/polling'
import { useDay } from '../../lib/day'

/** What the Logs screen knows of the run it follows. */
export interface FollowingRun {
  /** The agents work now, as GET /pipeline says it: the log is read again every 2 seconds until they stop. */
  following: boolean
  /** The day of the pipeline the page has read, for the one thing that needs a day by name: opening the file a row was read from. */
  day: string | undefined
}

/**
 * Follows the run for the Logs screen. The pipeline leads (`whileOn`: every 2 seconds while a step is at work) and the log is read again with it, by
 * the one timer. The screen leaving, or the run ending, takes the timer away.
 */
export function useFollowingRun(): FollowingRun {
  const api = useApi()
  const day = useDay()
  const pipeline = useQuery({ ...pipelineQuery(api, day), refetchInterval: whileOn(agentsWorking) })
  useReadAlong(pipeline, agentsWorking, [logsQuery(api, day, 'newest').queryKey])
  return { following: pipeline.data !== undefined && agentsWorking(pipeline.data), day: pipeline.data?.day }
}
