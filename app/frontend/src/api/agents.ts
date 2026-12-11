import { queryOptions, useQuery } from '@tanstack/react-query'
import { useDay } from '../lib/day'
import type { Api } from './api'
import { useApi } from './context'
import { useReadAlong } from './follow'
import { deskKey } from './keys'
import { logsQuery, type LogOrder } from './logs'
import { pipelineQuery } from './pipeline'
import { whileOn } from './polling'
import type { Schema } from './types'

// The answer of GET /agents by the names of the server's document. A part of an answer is named from the answer it is in.

/** The team that does steps 7 to 12 and what each did in the day's latest run of the agents or recheck, with the server's one sentence of it. */
export type Agents = Schema<'Agents'>
export type TeamAgent = Agents['agents'][number]
export type AgentRole = TeamAgent['role']
export type AgentLast = NonNullable<TeamAgent['last']>
/** A check of the engine that goes to a helper's stream: its id and its name. */
export type AgentCheck = TeamAgent['checks'][number]
/** How the judge marks a draft: its votes for each draft and the questions it answers. */
export type Judging = NonNullable<TeamAgent['judging']>
/** A hook the settings wire around the agents, with the walls of GET /controls it holds. Null in the answer when the settings could not be read. */
export type AgentHook = NonNullable<Agents['hooks']>[number]

/** Whether a run of the agents or a recheck works now, as GET /agents says it: its `running`. */
export const teamWorking = (team: Agents): boolean => team.running

/** Whether a run of the agents that can be stopped works: a recheck works too, but Stop stops the agents' run, and says nothing is running for a recheck. */
export const teamStoppable = (team: Agents): boolean => team.running && team.run?.mode !== 'recheck'

/**
 * GET /agents: the team and where each stands. It leads the screen's reading while a run of the agents or a recheck works (`running` is the server's
 * word for it): it is read again with the pipeline and the log by one timer (`useFollowingTeam`).
 */
export function agentsQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: deskKey('agents', day ?? null),
    queryFn: ({ signal }) => api.get('/api/agents', { query: { day }, signal }),
  })
}

/**
 * The team of the agents, followed. GET /agents leads (`whileOn`: every 2 seconds while the server says a run of the agents or a recheck is running),
 * and the pipeline and the log are read again with it by the same timer, so one run of the agents costs one timer, whatever the parts that show it.
 * The run ending, or the screen leaving, takes the timer away; a hidden tab reads nothing. The log is read again in the order the screen reads it in
 * (`order`): the key of the read that is on screen is the one that is read again.
 */
export function useFollowingTeam(order?: LogOrder) {
  const api = useApi()
  const day = useDay()
  const team = useQuery({ ...agentsQuery(api, day), refetchInterval: whileOn(teamWorking) })
  useReadAlong(team, teamWorking, [pipelineQuery(api, day).queryKey, logsQuery(api, day, order).queryKey])
  return team
}
