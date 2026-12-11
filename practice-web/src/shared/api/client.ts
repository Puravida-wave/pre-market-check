import { createHttp, type Http } from './http'
import { readStartPlaces, type StartPlace } from './start'
import { normaliseActivity, normaliseAnswerKey, normaliseJudgeOutcome, normaliseMeta, normalisePathOutcome, normaliseRun, normaliseSchedule, normaliseBoard, normaliseControls, normaliseDesk, normaliseReady, normaliseSetting, normaliseSettings, normaliseSource, normaliseTerminal, normaliseToday } from './normalise'
import type {
  ActivityEvent, ActivityPage, AgentStatus, AnswerKey, ChangeEvent, ConfirmationBody, DayFile, DecisionBody, EngineResult, FileEntry,
  HandoverResult, JudgeOutcome, Meta, PathOutcome, Board, BoardDecisionBody, Controls, Desk, DeskBody, Ready, RunState, Schedule, ScheduleBody, ScoreResult, Setting, SettingBody, SourceFile,
  TerminalCommand, TerminalEvent, TerminalPage, TerminalStatus, Today, Unchanged,
} from './types'

interface EventsHandlers {
  onOpen(): void
  onError(): void
  onChange(event: ChangeEvent): void
  onActivity(event: ActivityEvent): void
  onAgent(status: AgentStatus): void
  onTerminal(event: TerminalEvent): void
  /** The app was put back to its start: the server let go of every run, its feed and the terminal. */
  onReset(): void
}

interface EventsHandle {
  close(): void
}

/** One cell to change: the file, the line (the header is line 1), the column's name, the new text, and the name of the person who changes it. */
interface CellEdit {
  path: string
  line: number
  column: string
  value: string
  by: string
}

interface CellResult {
  ok: boolean
  changed: { path: string; line: number; column: string; before: string; after: string }[]
}

/** One function per endpoint the screens use. */
export interface Api {
  meta(): Promise<Meta>
  listFiles(scenario: string): Promise<{ files: FileEntry[] }>
  readFile(scenario: string, path: string): Promise<DayFile>
  /** The places that are running, for the link back to the start page. It needs no token. */
  start(): Promise<StartPlace[]>
  /** Who is working at this desk and what each role may decide. */
  desk(): Promise<Desk>
  /** Records who the person is: name, role, and whether they code. The server also puts their name on the job card and seeds the routing table. */
  putDesk(body: DeskBody): Promise<Desk>
  /** What the person has set so far, for the Your controls panel. */
  controls(): Promise<Controls>
  /** The 07:55 board for a day: each market's status, set by code from the desk's blocking list, with its blockers first. */
  board(scenario: string): Promise<Board>
  /** The execution lead's decision for a market, hold or trade, under their name. The server refuses any other role. */
  decideBoard(body: BoardDecisionBody): Promise<Board>
  /** Loads the saved practice run for the day, for when a live run fails or hits a rate limit. What the number check and the path check say of it is in the run. */
  loadSavedRun(scenario: string): Promise<void>
  /** Whether this machine is ready for the workshop: Python, the guard, Claude Code. `fresh` looks again and does not use what was found a moment ago. */
  ready(fresh?: boolean): Promise<Ready>
  /** A piece of the system itself, read only: a repo-relative path from the server's allowlist. Refused with 404 for any other. */
  source(path: string): Promise<SourceFile>
  /** Changes one cell of the practice morning's borrow data, under the name of the person who changes it. The server allows nothing else. */
  putCell(scenario: string, edit: CellEdit): Promise<CellResult>
  /** Puts the practice borrow data back as it came, under the name of the person who asks. */
  resetPractice(scenario: string, by: string): Promise<{ ok: boolean; restored: string[] }>
  /** The state of a day's run. `at` ("07:45") asks for the run judged at that time of day, when a later one is the latest: 404 `no_run_at` when none was. */
  getRun(scenario: string, version?: string, at?: string): Promise<RunState | Unchanged>
  /** Runs the checks. `at` ("07:45") sets the clock every market is judged at; without it the day's own clock counts. */
  runEngine(scenario: string, at?: string): Promise<EngineResult>
  /** Runs the checks again at `at` and writes what changed since the run before. */
  recheck(scenario: string, at?: string): Promise<{ ok: boolean; report: string }>
  /** The number check: code reopens every file the findings cite. */
  runCite(scenario: string): Promise<{ ok: boolean; passed: boolean }>
  score(scenario: string): Promise<ScoreResult>
  /** Grades the drafts of the day with the AI judge. It calls the model, so it takes a while. */
  runJudge(scenario: string): Promise<JudgeOutcome>
  /** Checks the agent's action log for the day, step by step. Code only: no model is called. */
  runPath(scenario: string): Promise<PathOutcome>
  decide(scenario: string, body: DecisionBody): Promise<{ ok: boolean }>
  confirmExplanation(scenario: string, body: ConfirmationBody): Promise<{ ok: boolean; record?: unknown }>
  answerKey(scenario: string): Promise<AnswerKey>
  /** Saves the answer key under the name of the person who wrote it. */
  putAnswerKey(scenario: string, key: Pick<AnswerKey, 'expected_findings' | 'expected_reviews'>, by: string): Promise<{ ok: boolean }>
  agent(): Promise<AgentStatus>
  /** Starts the full run: the agent investigates in the background. */
  startAgent(scenario: string): Promise<AgentStatus>
  activity(after: number): Promise<ActivityPage>
  openEvents(handlers: EventsHandlers): EventsHandle
  terminal(after: number): Promise<TerminalPage>
  /** Start the terminal with Claude Code, or with the person's own shell when no command is given. A running terminal is only resized. */
  startTerminal(cols: number, rows: number, command?: TerminalCommand): Promise<TerminalStatus>
  terminalInput(data: string): Promise<unknown>
  resizeTerminal(cols: number, rows: number): Promise<unknown>
  stopTerminal(): Promise<TerminalStatus>
  settings(): Promise<Setting[]>
  putSetting(body: SettingBody): Promise<Setting>
  schedule(): Promise<Schedule>
  putSchedule(body: ScheduleBody): Promise<Schedule>
  today(): Promise<Today>
  /** Writes runs/handover.md and answers its text. */
  writeHandover(): Promise<HandoverResult>
  /** Puts the app back to the start state, under a person's own name: every run, answer, limit and decision is removed, and the new record begins with who reset. */
  resetWorkshop(by: string): Promise<unknown>
  /** What a reset would put back and remove, before it is pressed. */
  resetPreview(): Promise<{ replaces: string[]; removes: string[]; record?: string[] }>
}

const seg = encodeURIComponent

function parseJson<T>(raw: string): T | null {
  try {
    return JSON.parse(raw) as T
  } catch {
    return null
  }
}

export function createRealApi(http: Http = createHttp()): Api {
  const get = <T,>(path: string, timeoutMs?: number) => http.request<T>('GET', path, { timeoutMs })
  const post = <T,>(path: string, body?: unknown, timeoutMs?: number) => http.request<T>('POST', path, { body, timeoutMs })
  return {
    meta: async () => normaliseMeta(await get<unknown>('/api/meta')),
    start: async () => readStartPlaces(await get<unknown>('/api/start')),
    listFiles: (s) => get(`/api/scenarios/${seg(s)}/files`),
    readFile: (s, path) => get(`/api/scenarios/${seg(s)}/file?path=${seg(path)}`),
    board: async (s) => normaliseBoard(await get<unknown>(`/api/board?day=${seg(s)}`)),
    decideBoard: async (body) => normaliseBoard(await post<unknown>('/api/board/decision', body)),
    loadSavedRun: async (s) => {
      await post<unknown>(`/api/runs/${seg(s)}/use-saved`, {}, 120000)
    },
    desk: async () => normaliseDesk(await get<unknown>('/api/desk')),
    putDesk: async (body) => normaliseDesk(await http.request<unknown>('PUT', '/api/desk', { body })),
    controls: async () => normaliseControls(await get<unknown>('/api/controls')),
    ready: async (fresh) => normaliseReady(await get<unknown>(fresh ? '/api/ready?fresh=1' : '/api/ready')),
    source: async (path) => normaliseSource(await get<unknown>(`/api/source?path=${seg(path)}`), path),
    putCell: (s, edit) => http.request('PUT', `/api/scenarios/${seg(s)}/cell`, { body: edit }),
    resetPractice: (s, by) => post(`/api/scenarios/${seg(s)}/reset`, { by }),
    getRun: async (s, version, at) => {
      const asked = [version ? `version=${seg(version)}` : '', at ? `at=${seg(at)}` : ''].filter(Boolean).join('&')
      return normaliseRun(await get<unknown>(`/api/runs/${seg(s)}${asked ? `?${asked}` : ''}`))
    },
    runEngine: (s, at) => post(`/api/runs/${seg(s)}/engine`, { until: 6, phase: 'auto', ...(at ? { at } : {}) }, 120000),
    recheck: (s, at) => post(`/api/runs/${seg(s)}/recheck`, at ? { at } : {}, 120000),
    runCite: (s) => post(`/api/runs/${seg(s)}/cite`, {}, 60000),
    score: (s) => post(`/api/runs/${seg(s)}/score`, undefined, 60000),
    runPath: async (s) => normalisePathOutcome(await post<unknown>(`/api/runs/${seg(s)}/path`, {}, 120000)),
    runJudge: async (s) => normaliseJudgeOutcome(await post<unknown>(`/api/runs/${seg(s)}/judge`, {}, 300000)),
    decide: (s, body) => post(`/api/runs/${seg(s)}/approvals`, body),
    confirmExplanation: (s, body) => post(`/api/runs/${seg(s)}/confirmations`, body),
    answerKey: async (s) => normaliseAnswerKey(await get<unknown>(`/api/answer-key/${seg(s)}`)),
    putAnswerKey: (s, key, by) => http.request('PUT', `/api/answer-key/${seg(s)}`, { body: { ...key, by } }),
    agent: () => get('/api/agent'),
    startAgent: (s) => post('/api/agent/start', { scenario: s, mode: 'run' }),
    activity: async (after) => normaliseActivity(await get<unknown>(`/api/activity?after=${after}`)),
    openEvents(handlers) {
      const source = new EventSource('/api/events')
      source.onopen = () => handlers.onOpen()
      source.onerror = () => handlers.onError()
      const on = <T,>(name: string, fn: (value: T) => void) =>
        source.addEventListener(name, (event) => {
          const value = parseJson<T>((event as MessageEvent<string>).data)
          if (value !== null) fn(value)
        })
      on<ChangeEvent>('change', handlers.onChange)
      on<ActivityEvent>('activity', handlers.onActivity)
      on<AgentStatus>('agent', handlers.onAgent)
      on<TerminalEvent>('terminal', handlers.onTerminal)
      // A reset is heard whatever it carries: the page starts again and reads everything afresh.
      source.addEventListener('reset', () => handlers.onReset())
      return { close: () => source.close() }
    },
    terminal: async (after) => normaliseTerminal(await get<unknown>(`/api/terminal?after=${after}`)),
    startTerminal: (cols, rows, command) => post('/api/terminal/start', command ? { cols, rows, command } : { cols, rows }),
    terminalInput: (data) => post('/api/terminal/input', { data }),
    resizeTerminal: (cols, rows) => post('/api/terminal/resize', { cols, rows }),
    stopTerminal: () => post('/api/terminal/stop'),
    settings: async () => normaliseSettings(await get<unknown>('/api/settings')),
    putSetting: async (body) => normaliseSetting(await http.request<unknown>('PUT', '/api/settings', { body })),
    schedule: async () => normaliseSchedule(await get<unknown>('/api/schedule')),
    putSchedule: async (body) => normaliseSchedule(await http.request<unknown>('PUT', '/api/schedule', { body })),
    today: async () => normaliseToday(await get<unknown>('/api/today')),
    writeHandover: () => post('/api/handover', {}),
    resetWorkshop: (by) => post('/api/reset', { by }),
    resetPreview: () => get('/api/reset'),
  }
}
