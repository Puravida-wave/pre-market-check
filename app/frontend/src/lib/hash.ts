import { matchPath } from 'react-router'

/** The address of a screen, and of a part of it when it has one: `#/run/trigger` is the screen `run` and its part `trigger`. The router reads the hash. */
export const hrefOf = (screen: string, part?: string): string => (part === undefined ? `#/${screen}` : `#/${screen}/${part}`)

/** The part of Run that holds the agents of the fleet: `#/run/agents/<name>` is the Run screen with that agent open in the panel. */
export const AGENTS_PART = 'agents'

/**
 * The route of an agent of the fleet, for the router, by the name the server gave it. A step of Run is `/run/<key>`: an agent's is one part further,
 * so that no step's key and no agent's name meet.
 */
export const agentPathOf = (name: string): string => `/run/${AGENTS_PART}/${encodeURIComponent(name)}`

/** The address of an agent of the fleet, for a link: `#/run/agents/<name>`. */
export const agentHrefOf = (name: string): string => `#${agentPathOf(name)}`

/** A part of an address as it was written, or null when it is not written as an address is (a `%` that stands for nothing). */
function written(part: string): string | null {
  try {
    return decodeURIComponent(part)
  } catch {
    return null
  }
}

/** The agent the address names now, by the name the server gave it, or null when it names none: `#/run/agents/<name>`, read as the router reads it. */
export function agentOf(hash: string): string | null {
  const name = matchPath(`/run/${AGENTS_PART}/:name`, hash.replace(/^#/, ''))?.params.name
  return name === undefined ? null : written(name)
}
