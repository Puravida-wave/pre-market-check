import { api } from '../../shared/api'
import { plainMessage } from '../../shared/api/errors'
import { LiveConnection, type ConnectionKind } from '../../shared/api/live'
import type { ActivityEvent, AgentStatus, RunState, TerminalEvent } from '../../shared/api/types'
import { createStore, useStore } from '../../shared/hooks/store'

export interface RunSlot {
  status: 'loading' | 'ready' | 'error'
  data: RunState | null
  error: string | null
  /** The agent's state when this run was fetched. See askWithVersion. */
  agentKey?: string
}

/** What about the agent changes what a run looks like: the step it is working on is `active` only while it works. */
export function agentKey(agent: AgentStatus | null): string {
  return agent ? `${agent.running ? 1 : 0}|${agent.scenario ?? ''}` : ''
}

/**
 * A run's version only moves when a file in runs/<day>/ changes. The agent starting or stopping moves nothing on disk,
 * yet it turns a step from active to waiting. So the version is only sent when the agent is in the state it was in when
 * the held run was fetched. Otherwise the whole run is asked for again.
 */
export function askWithVersion(held: RunSlot | null, currentAgentKey: string, force: boolean): string | undefined {
  if (force || !held?.data || held.agentKey !== currentAgentKey) return undefined
  return held.data.version
}

interface LiveState {
  connection: ConnectionKind
  runs: Record<string, RunSlot>
  agent: AgentStatus | null
}

export const liveStore = createStore<LiveState>({
  connection: 'connecting',
  runs: {},
  agent: null,
})

export const useLive = <S,>(selector: (s: LiveState) => S, eq?: (a: S, b: S) => boolean): S => useStore(liveStore, selector, eq)

// ---- activity lives in its own store so a busy feed never re-renders the run ---------------------------------------
interface ActivityState {
  events: ActivityEvent[]
  status: 'loading' | 'ready' | 'error'
  error: string | null
}

const MAX_EVENTS = 1500

export const activityStore = createStore<ActivityState>({ events: [], status: 'loading', error: null })
export const useActivity = <S,>(selector: (s: ActivityState) => S): S => useStore(activityStore, selector)

/** Add events the feed has not seen. Duplicates (same seq) are dropped, so either reading of `after` is safe. */
export function mergeEvents(existing: ActivityEvent[], incoming: ActivityEvent[]): ActivityEvent[] {
  const seen = new Set(existing.map((e) => e.seq))
  const fresh = incoming.filter((e) => !seen.has(e.seq))
  if (!fresh.length) return existing
  const merged = [...existing, ...fresh].sort((a, b) => a.seq - b.seq)
  return merged.length > MAX_EVENTS ? merged.slice(merged.length - MAX_EVENTS) : merged
}

function addActivity(events: ActivityEvent[]): void {
  activityStore.patch({ events: mergeEvents(activityStore.get().events, events), status: 'ready', error: null })
}

export async function loadActivity(): Promise<void> {
  try {
    const events = activityStore.get().events
    addActivity((await api.activity(events.length ? events[events.length - 1]!.seq : 0)).events)
  } catch (error) {
    if (activityStore.get().status === 'loading') activityStore.patch({ status: 'error', error: plainMessage(error) })
    throw error
  }
}

// ---- the run of the day being looked at ------------------------------------------------------------------------------
/**
 * A run is held under its key: the day's own name for the latest run, and `day@07:45` for the run judged at that time of day. The two differ after a
 * recheck at 14:15, when the latest run is no longer the morning's.
 */
export const runKey = (day: string, at?: string | null): string => (at ? `${day}@${at}` : day)
const dayOf = (key: string): string => key.split('@')[0]!
const atOf = (key: string): string | undefined => (key.includes('@') ? key.split('@')[1] : undefined)

/**
 * The run a screen shows: the one judged at `at` when there is one, else the latest. While the asked one is on its way, the latest is shown only
 * when it is itself judged at that time, so a screen never shows a run of another time for a moment.
 */
export function pickRun(latest: RunSlot | null, asked: RunSlot | null, at: string | null): RunSlot | null {
  if (!at || !asked) return latest
  if (asked.status === 'ready' && asked.data) return asked
  if (asked.status === 'loading' && latest?.data?.run?.at !== at) return asked
  return latest
}

/** The run of the day to show for the time a screen is about. */
export const useRun = (day: string, at: string | null): RunSlot | null => {
  const latest = useLive((s) => s.runs[day] ?? null)
  const asked = useLive((s) => (at ? s.runs[runKey(day, at)] ?? null : null))
  return pickRun(latest, asked, at)
}

/** A load in flight. A second ask while it runs does not start another: it asks the one that runs to go round again, and waits for it. */
interface Inflight {
  dirty: boolean
  /** Someone asked for the whole run, not "has it changed". It is kept until the next round has asked. */
  force: boolean
  done: Promise<void>
}
const inflight = new Map<string, Inflight>()
let watched = new Set<string>()

function setSlot(name: string, slot: RunSlot): void {
  liveStore.patch({ runs: { ...liveStore.get().runs, [name]: slot } })
}

/**
 * Fetch a day's run. Asks with the version it holds, so an unchanged run costs one tiny answer.
 * The promise settles when the run held is the one the server has now, however many asks were folded into one load.
 */
export function loadRun(name: string, force = false): Promise<void> {
  const running = inflight.get(name)
  if (running) {
    running.dirty = true
    running.force = running.force || force
    return running.done
  }
  const entry: Inflight = { dirty: false, force, done: Promise.resolve() }
  inflight.set(name, entry)
  entry.done = (async () => {
    try {
      do {
        entry.dirty = false
        const forceNow = entry.force
        entry.force = false
        const held = liveStore.get().runs[name] ?? null
        const key = agentKey(liveStore.get().agent)
        if (!held) setSlot(name, { status: 'loading', data: null, error: null })
        try {
          const answer = await api.getRun(dayOf(name), askWithVersion(held, key, forceNow), atOf(name))
          if ('unchanged' in answer) setSlot(name, { status: 'ready', data: held?.data ?? null, error: null, agentKey: key })
          else setSlot(name, { status: 'ready', data: answer, error: null, agentKey: key })
        } catch (error) {
          const keep = liveStore.get().runs[name]?.data ?? null
          setSlot(name, { status: keep ? 'ready' : 'error', data: keep, error: plainMessage(error), agentKey: held?.agentKey })
          throw error
        }
      } while (entry.dirty)
    } finally {
      inflight.delete(name)
    }
  })()
  return entry.done
}

/** Watch a day: its latest run, and the run judged at `at` when a screen is about that time of day. */
export function watchRun(day: string | null, at: string | null = null): void {
  watched = new Set(day ? [runKey(day), ...(at ? [runKey(day, at)] : [])] : [])
  watched.forEach((key) => void loadRun(key).catch(() => undefined))
}

/** The keys of a day that are held or watched: the latest run, and any run asked for by its time. */
const keysOf = (day: string): string[] => [...new Set([...watched, ...Object.keys(liveStore.get().runs)])].filter((key) => dayOf(key) === day)

/** Ask again for every run of the day that is held, whole: something changed that the version does not tell. */
export async function reloadRun(day: string): Promise<void> {
  await Promise.all((keysOf(day).length ? keysOf(day) : [day]).map((key) => loadRun(key, true).catch(() => undefined)))
}

/** Take a new agent status. When it changes what a run looks like, the watched runs are fetched again at once. */
function setAgent(next: AgentStatus): void {
  const prev = liveStore.get().agent
  liveStore.patch({ agent: next })
  if (prev && agentKey(prev) !== agentKey(next)) watched.forEach((key) => void loadRun(key).catch(() => undefined))
}

// ---- the terminal: output comes on the same stream, and the terminal feature listens here ------------------------------
interface TerminalListener {
  /** One `terminal` event from the stream. */
  event(event: TerminalEvent): void
  /** The stream opened again, or the 2 second fallback ran: ask for anything missed. */
  catchUp(): void
}

const terminalListeners = new Set<TerminalListener>()

export function listenTerminal(listener: TerminalListener): () => void {
  terminalListeners.add(listener)
  return () => terminalListeners.delete(listener)
}

// ---- a reset: the server let go of every run, its feed and the terminal, and says so to every open page ------------------
const resetListeners = new Set<() => void>()

/** Hear that the app was put back to its start, from this page or another one. */
export function listenReset(listener: () => void): () => void {
  resetListeners.add(listener)
  return () => resetListeners.delete(listener)
}

// ---- the connection -----------------------------------------------------------------------------------------------------
let connection: LiveConnection | null = null

async function catchUp(strict: boolean): Promise<void> {
  const jobs: Promise<unknown>[] = [loadActivity(), api.agent().then(setAgent)]
  watched.forEach((key) => jobs.push(loadRun(key)))
  terminalListeners.forEach((l) => l.catchUp())
  const results = await Promise.allSettled(jobs)
  if (strict && results.every((r) => r.status === 'rejected')) throw new Error('offline')
}

export function startLive(): void {
  if (connection) return
  connection = new LiveConnection(api, {
    onStatus: (connection) => liveStore.patch({ connection }),
    onChange: (event) => keysOf(event.scenario).forEach((key) => void loadRun(key).catch(() => undefined)),
    onActivity: (event) => addActivity([event]),
    onAgent: setAgent,
    onTerminal: (event) => terminalListeners.forEach((l) => l.event(event)),
    onReset: () => resetListeners.forEach((l) => l()),
    poll: () => catchUp(true),
    resync: () => catchUp(false),
  })
  void loadActivity().catch(() => undefined)
  connection.start()
}

export function stopLive(): void {
  connection?.stop()
  connection = null
}
