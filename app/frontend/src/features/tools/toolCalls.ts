import type { Api } from '../../api/api'
import {
  saidAgents, saidChecks, saidPath, saidRecheck, saidReset, saidSavedRun, saidScheduler, saidScore, saidStopped, type ToolName, type ToolSaid,
} from './toolWords'
import type { Tools } from './useTools'

/** The checks, the score, the path check and the sandbox's tools run the engine before they answer: they can take a while. */
const LONG_MS = 120_000

/** A tool to start: its name, for the line that says it is working, and the one call it makes. */
export interface Start {
  tool: ToolName
  call: (api: Api) => Promise<ToolSaid>
}

/** Starts a tool, unless one is working already. */
export type Begin = (tool: Start['tool'], call: Start['call']) => void

/** The tools that start something, each with the call it makes. */
export type Starts = Omit<Tools, 'busy' | 'last' | 'result' | 'process' | 'dismiss'>

/** The body of a tool that works on a day: the day the address names, or none, and the server then means the day the desk opened on. */
const bodyOf = (day: string | undefined, by: string) => (day === undefined ? { by } : { day, by })

/**
 * What each tool asks of the server, under the name of the person who pressed it: one call, and what the server answered said in the tool's own words.
 * The checks take a time of day to judge the day at (`at`) only in the sandbox; the saved run takes no name, for it changes nothing a person decided.
 */
export function startsOf(day: string | undefined, begin: Begin): Starts {
  return {
    runChecks: (by, at) => begin('checks', async (api) => saidChecks(
      await api.post('/api/checks', { body: at === null ? bodyOf(day, by) : { ...bodyOf(day, by), at }, timeoutMs: LONG_MS }),
    )),
    runAgents: (by) => begin('agents', async (api) => saidAgents(await api.post('/api/agents', { body: bodyOf(day, by) }))),
    stopAgents: (by) => begin('stop', async (api) => {
      await api.post('/api/agents/stop', { body: bodyOf(day, by) })
      return saidStopped()
    }),
    recheck: (by) => begin('recheck', async (api) => saidRecheck(await api.post('/api/recheck', { body: bodyOf(day, by) }))),
    startScheduler: (by) => begin('scheduler', async (api) => {
      const started = await api.post('/api/scheduler/start', { body: { by } })
      return saidScheduler(started.running, started.process)
    }),
    stopScheduler: (by) => begin('scheduler', async (api) => saidScheduler((await api.post('/api/scheduler/stop', { body: { by } })).running)),
    score: (by) => begin('score', async (api) => saidScore(await api.post('/api/tests/score', { body: bodyOf(day, by), timeoutMs: LONG_MS }))),
    checkPath: (by) => begin('path', async (api) => saidPath(await api.post('/api/tests/path', { body: bodyOf(day, by), timeoutMs: LONG_MS }))),
    loadSavedRun: () => begin('saved', async (api) => saidSavedRun(
      await api.post('/api/sandbox/saved-run', { body: day === undefined ? {} : { day }, timeoutMs: LONG_MS }),
    )),
    reset: (by) => begin('reset', async (api) => saidReset(await api.post('/api/sandbox/reset', { body: { by }, timeoutMs: LONG_MS }))),
  }
}
