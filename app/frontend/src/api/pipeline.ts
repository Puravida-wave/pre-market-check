import { queryOptions, useQuery } from '@tanstack/react-query'
import { useDay } from '../lib/day'
import type { Api } from './api'
import { useApi } from './context'
import { useReadOnceAtTheEnd } from './follow'
import { deskKey } from './keys'
import { whileOn } from './polling'
import { dayRuns, useProcesses } from './processes'
import type { Schema } from './types'

export type Pipeline = Schema<'Pipeline'>
export type PipelineFile = Schema<'PipelineFile'>
export type PipelineStep = Schema<'PipelineStep'>
export type PipelineBlock = Schema<'PipelineBlock'>
export type StepWho = PipelineStep['who']
export type StepStatus = PipelineStep['status']

/** Whether the agents work now, as GET /pipeline says it: a step is at work. */
export const agentsWorking = (pipeline: Pipeline): boolean => pipeline.steps.some((step) => step.status === 'active')

/**
 * GET /pipeline: the steps of the run, where it stands, and every file it read. A day with no run has every step idle and no totals. The screens that
 * show the run (Sources, Run) read it through this one query, so the page asks the server once for both.
 */
export function pipelineQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: deskKey('pipeline', day ?? null),
    queryFn: ({ signal }) => api.get('/api/pipeline', { query: { day }, signal }),
  })
}

/**
 * The pipeline of the day that is open, followed. While a process of the day runs (GET /processes, the one read the page already keeps of them, so no
 * second poll asks whether one does) the pipeline is read every 2 seconds, and once more when the process has ended, so that the steps move as the run
 * does and end as the record says. With nothing running it is read once, and when the page asks for it again.
 */
export function usePipeline() {
  const api = useApi()
  const day = useDay()
  const processes = useProcesses()
  const running = processes.data !== undefined && dayRuns(processes.data)
  const pipeline = useQuery({ ...pipelineQuery(api, day), refetchInterval: whileOn<Pipeline>(() => running) })
  useReadOnceAtTheEnd(running, () => void pipeline.refetch({ cancelRefetch: false }))
  return pipeline
}
