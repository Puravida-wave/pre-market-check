import type { UseQueryResult } from '@tanstack/react-query'
import type { Agents } from '../../api/agents'
import { teamWorking } from '../../api/agents'
import type { Logs } from '../../api/logs'
import type { Pipeline } from '../../api/pipeline'
import { Part } from '../../components/Part'
import { ReadingLine } from '../../components/ReadingLine'
import { AgentsNowPart } from './fleet/AgentsNowPart'
import { FleetPart } from './fleet/FleetPart'
import { TeamPart } from './fleet/TeamPart'
import './fleet/fleet.css'

interface FleetCardsProps {
  agents: UseQueryResult<Agents>
  pipeline: Pipeline
  logs: UseQueryResult<Logs>
}

/**
 * The fleet, at the top of Run, in two cards: the diagram, and the team as a table with what the agents are doing now under it. The team is read once
 * for the screen, with the pipeline and the log that it follows while a run works. While it is not read, or when the server refused it, the first card
 * says so in the server's words and draws nothing of the rest: the other cards of Run are still there.
 */
export function FleetCards({ agents, pipeline, logs }: FleetCardsProps) {
  const team = agents.data
  if (team === undefined) return <Part title="The fleet"><ReadingLine query={agents} what="the agents" /></Part>
  return (
    <>
      <FleetPart team={team} pipeline={pipeline} />
      <TeamPart team={team}>
        <AgentsNowPart logs={logs} working={teamWorking(team)} />
      </TeamPart>
    </>
  )
}
