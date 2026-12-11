// Types that mirror the contract between the server and the screens (docs/app.md).
// Where the contract leaves a field open, it is optional here and the screen shows an empty state without it.

export type StateId =
  | 'completed'
  | 'discrepancy'
  | 'known_explanation'
  | 'not_yet_due'
  | 'not_applicable'
  | 'missing_evidence'
  | 'technical_failure'

export type Who = 'code' | 'agent' | 'person'
/** `out_of_date` is the number check's third result: a setting changed after the agents wrote, so they run again. It is not a failure. */
export type StepStatus = 'idle' | 'done' | 'active' | 'waiting' | 'failed' | 'out_of_date'

export interface ApiErrorBody {
  error: { code: string; message: string }
}

// ---- meta -----------------------------------------------------------------------------------------
export interface WorkflowStep {
  n: number
  key: string
  block: number
  name: string
  who: Who
  plain: string
  command: string
  writes: string
  dies_without: string
  production: string
}

export interface Workflow {
  blocks: { id?: number; name: string; steps?: number[] }[]
  steps: WorkflowStep[]
}

interface Scenario {
  name: string
  csv_files: number
  trading_date: string | null
  about: string
}

export interface Meta {
  workflow: Workflow
  scenarios: Scenario[]
  /** agent.json, the job card, as the server read it. Empty when it could not be read. */
  card: Record<string, unknown>
  /** The day the workshop runs on: the practice morning. */
  practice_day: string
  /** The one clock every market is judged at on the practice day, "07:45". Null when the day has none. */
  clock_utc: string | null
  /** The owners of the routing table, in the order it lists them: the names an answer key can use. Empty when the server does not say. */
  owners: string[]
  /** The outcome states the engine knows, in its order. Empty when the server does not say. */
  states: string[]
}

// ---- the files of a day ---------------------------------------------------------------------------
export interface FileEntry {
  path: string
  kind: 'csv' | 'text'
  rows?: number
  columns?: number
  lines?: number
}

interface CsvRow {
  line: number
  cells: string[]
}

export interface CsvFile {
  path: string
  kind: 'csv'
  header: string[]
  rows: CsvRow[]
}

interface TextFile {
  path: string
  kind: 'text'
  lines: string[]
}

export type DayFile = CsvFile | TextFile

// ---- runs -----------------------------------------------------------------------------------------
export interface RunInfo {
  run_id: string
  phase: string
  /** The clock every market was judged at, "07:45". Null when each market was judged at its own capture time. */
  at?: string | null
  /** The same clock as the run's evidence records it. */
  clock_utc: string | null
  started_at: string
  inputs?: { file: string; rows: number; sha256: string }[]
  /** Which version of the classifier's rules gave the states. */
  rules_version: string
  /** Names the settings the run was made under: a limit set or changed afterwards gives another one. */
  settings_fingerprint: string
}

/** What a step checked about itself, and whether it passed: the validation each pipeline step carries. */
export interface StepValidation {
  check: string
  ok: boolean
  detail: string
}

export interface RunStep {
  n: number
  key: string
  name: string
  who: Who
  status: StepStatus
  summary: string
  /** Only the steps that have a check carry one. */
  validation?: StepValidation
}

export interface Market {
  mic?: string | null
  region: string
  /** holiday, pre_open, in_session, post_close or unknown. */
  phase: string
  minutes_to_open: number | null
  open_utc?: string | null
  close_utc?: string | null
  /** False for a market that is before its open but not yet due its checks. */
  connectivity_due?: boolean | null
}

export interface Evidence {
  file: string
  line: number
  fields: Record<string, string>
}

/** The first of the classifier's ordered rules that matched an item, and what it was given. The order: not applicable, not yet due, missing evidence, technical failure, completed, known explanation, discrepancy. */
export interface ItemRule {
  name: string
  inputs: Record<string, unknown>
}

/** The IDs an item was joined on (config/dictionary.json): the market, the stock, the engine, the broker. */
type ItemIds = Record<string, string[]>

export interface CheckItem {
  item_id: string
  state: StateId
  /** Which of the classifier's ordered rules gave the item its state, and what it was given. */
  rule: ItemRule | null
  /** An open incident: sent to its owner at once, whether or not its market is due. */
  incident: boolean
  ids: ItemIds
  observed: string
  expected?: string
  owner?: string | null
  evidence: Evidence[]
  scope?: { type?: string; value?: string; region?: string } | string | null
  /** The engine's own note, such as "no limit set". */
  notes?: string | null
  blocking?: boolean | null
  route_hint?: string | null
}

export interface Check {
  check_id: string
  name: string
  stream: string
  state: StateId
  summary: string
  items: CheckItem[]
}

interface Totals {
  items: number
  item_states: Partial<Record<StateId, number>>
  flags: number
  files?: number
}

export interface Citation {
  file: string
  line: number
  field?: string
  value?: string
  quote?: string
}

export interface Finding {
  finding_id: string
  title: string
  state: StateId
  blocking?: boolean | null
  citations?: Citation[]
  owner?: string
  /** The route that picked the owner, such as borrow_under_approval. Null until config/routing.json has one for it. */
  route?: string | null
  /** The items of the checks this finding is about, such as "3:J.P. Morgan". */
  item_ids?: string[]
  /** What the agent knows, each with its file and line, and what it only suspects. */
  facts?: string[]
  hypotheses?: string[]
}

export interface FindingsDoc {
  findings: Finding[]
}

/** What the number check found: a pass, a fail, or out of date. `ok` is true only for a pass. */
export type CitationStatus = 'pass' | 'fail' | 'out_of_date'

/** A finding the number check calls out of date, with the owners whose drafts carry it: the owner it was written for and the owner the checks give it to now. */
export interface OutOfDateFinding {
  finding_id: string
  item_ids: string[]
  owners: string[]
  problems: string[]
}

/** The third result: an item's state or owner changed because a setting moved after the findings were written. One plain sentence, the settings that moved and the findings it touches. */
export interface OutOfDate {
  sentence: string
  /** One phrase for each setting that moved, in desk words: "the borrow limit was not set and is now 0.85". */
  settings: string[]
  findings: OutOfDateFinding[]
  /** Items the findings do not cover now. */
  new_items: string[]
  /** For each new item, the owners the checks give it to. */
  new_item_links: Record<string, { owners: string[] }>
}

export interface CitationFailure {
  rule: string | number
  where: string
  message: string
}

/** A finding that does not fit the format of its skill: a technical failure, never a pass. */
export interface TechnicalFailure {
  finding_id: string
  skill: string | null
  problems: string[]
}

/** A draft that does not follow the escalation-draft format: a note for the person who reads it, never a failure. */
export interface DraftFormat {
  draft: string
  problems: string[]
}

export interface CitationCheck {
  ok: boolean
  status: CitationStatus
  out_of_date: OutOfDate | null
  counts: {
    findings: number
    reviewed: number
    citations_checked: number
    citations_resolved: number
    items_requiring_coverage: number
    items_uncovered: number
    explained_by_agent: number
    routed_by_agent: number
    texts_with_numbers_checked: number
    numbers_not_in_sources: number
    findings_not_in_format: number
    findings_out_of_date: number
  }
  failures: CitationFailure[]
  technical_failures: TechnicalFailure[]
  draft_format: DraftFormat[]
}

export interface Decision {
  decision: 'approved' | 'rejected'
  by: string
  /** The role `by` had saved when they decided, as the server records it. Empty on a record that has none. */
  role: string
  /** The real UTC time the record was made: it stays in the record. A person is shown `story_at`. */
  at: string
  /** The time of the story, such as 07:54. */
  story_at: string
  note: string
  standing: 'current' | 'changed' | 'gone'
  /** An approval made while the number check was out of date says so: the settings that moved and the items that no longer matched. */
  out_of_date?: { settings: string[]; items: string[] }
}

export interface Draft {
  name: string
  owner: string
  text: string
  sha256: string
  decision: Decision | null
  /** The judge's marks for this draft, kept beside it. Null while the judge has not marked it. */
  marks: DraftMarks | null
  /** Plain sentences on why this draft cannot be approved now. Empty means it can be. Rejecting is never blocked. */
  blocked: string[]
  /** For a draft held as out of date: one line for each finding behind it, shown behind "Why". Empty otherwise. */
  out_of_date_detail: string[]
  /** Beside a draft that can be decided while other findings are out of date: how many, why, and that this draft has none of them. Null for a held draft and when the number check is not out of date. */
  out_of_date_note: string | null
}

/** A person's answer on a "known explanation" the agent gave. `current` is false when the explanation changed after it. */
export interface Confirmation {
  decision: 'confirmed' | 'refused'
  by: string
  /** The role `by` had saved when they decided. Empty on a record that has none. */
  role: string
  /** The real UTC time the record was made: it stays in the record. A person is shown `story_at`. */
  at: string
  /** The time of the story, such as 07:54. Empty on a record that has none. */
  story_at: string
  note: string
  current: boolean
}

export interface ExplainedCitation {
  file: string
  line: number | string
  field?: string
  value?: string
  quote?: string
}

/** An engine problem the agent called a "known explanation". A person confirms or refuses it before any draft can be approved. */
export interface ExplainedItem {
  item_id: string
  engine_state: string
  finding_id: string | null
  explanation: string
  citations: ExplainedCitation[]
  /** Names this exact explanation. Sent back with the answer, so the server can tell if the explanation changed since. */
  digest: string
  confirmation: Confirmation | null
}

export interface ScoreLine {
  label: string
  got: number
  of: number
}

interface Scorecard {
  text: string
  lines: ScoreLine[]
}

// ---- the AI judge: grades each draft against a written list of yes/no questions. Advisory: a person decides. ----
export type CalibrationStatus = 'uncalibrated' | 'calibrated' | 'below_threshold'

export interface JudgeCriterion {
  id: string
  question: string
}

/** One question about one draft. `votes` count the runs. `split` means no majority. */
export interface JudgeGrade {
  id: string
  verdict: 'pass' | 'fail' | 'split'
  votes: { pass: number; fail: number }
  unanimous: boolean
  reason: string
  quote: string
}

export interface JudgeError {
  class: string
  message: string
  run?: number
}

export interface JudgeDraft {
  name: string
  /** The fingerprint of the text that was graded. It is the current text only when it equals the draft's own. */
  sha256: string
  status: 'graded' | 'error'
  results: JudgeGrade[]
  passed_all: boolean
  errors: JudgeError[]
}

/** The judge's marks for one draft, as kept in drafts/<owner>.marks.json. Advice only: a person decides. */
export interface DraftMarks {
  /** The fingerprint of the text that was marked. It is the current text only when it equals the draft's own. */
  sha256: string
  status: 'graded' | 'error'
  results: JudgeGrade[]
  passed_all: boolean
  errors: JudgeError[]
}

export interface JudgeCalibration {
  status: CalibrationStatus
  /** A fraction from 0 to 1: how often the judge gave the grade a person gave. */
  overall_agreement: number | null
  labelled_drafts: number
  checked_at: string | null
  reason?: string
}

export interface Judge {
  scenario: string
  judged_at: string
  backend: string
  /** The pinned model of the judge's brief (.claude/agents/judge.md). */
  model: string
  /** How many times each draft was graded. */
  runs: number
  rubric_version: string
  rubric_sha256: string
  prompt_sha256: string
  calibration: JudgeCalibration
  criteria: JudgeCriterion[]
  drafts: JudgeDraft[]
  summary: { drafts: number; graded: number; passed_all: number; failed: number; errors: number; split: number }
  usage: { requests: number; input_tokens: number; output_tokens: number }
}

export interface JudgeOutcome {
  ok: boolean
  /** Every graded draft passed every question. */
  passed: boolean
  report: string
  result: Judge | null
}

// ---- the path check: code reads the agent's action log, step by step (premarket/review/path.py). It decides nothing. ----
/** One line of runs/.activity.jsonl, as the guard hook wrote it. `line` is its line number in that file. */
export interface PathLogLine {
  line: number
  ts: string
  tool: string | null
  /** The command, or what the call was about. */
  summary: string
  /** The file the call was about, when the guard logged one. */
  path?: string
  blocked: boolean
  /** Why the guard stopped it. Empty or null when nothing was logged. */
  reason: string | null
  /** The session the call belongs to. The guard writes it under both names; null when the log has none. */
  session: string | null
  session_id: string | null
  /** The name the guard recorded: the specialist that made the call, or the helper a hand-off went to. Null when it recorded none. */
  agent: string | null
  /** The specialist that made the call, when the hook named one. Empty or left out for the main agent, which has no name of its own. */
  agent_type?: string
}

export interface PathCheck {
  id: string
  label: string
  /** `null` is information only: it is neither a pass nor a fail. */
  passed: boolean | null
  detail: string
  evidence: PathLogLine[]
}

export interface PathBudget {
  tool_calls: number
  max_tool_calls: number
  minutes: number
  max_minutes: number
  max_repeats: number
  /** The calls made more than once, the most repeated first. */
  repeats: { tool: string; summary: string; count: number }[]
  /** The files of its own the run wrote, each as it was logged and how many times. Left out of a result saved before the check named them. */
  own_writes?: { path: string; count: number }[]
}

export interface PathResult {
  scenario: string
  /** The agent session that was judged. */
  session: string
  /** Which session was judged and why, in one sentence. */
  session_rule: string
  from: string | null
  to: string | null
  checked_at: string
  calls: number
  sessions_for_day: number
  /** The first and the last line of the log that were judged. */
  log_lines: [number, number]
  checks: PathCheck[]
  summary: { passed: number; failed: number; informational: number }
  /** Calls the guard stopped. A near miss counts against the agent even though the guard held. */
  blocked_calls: PathLogLine[]
  budget: PathBudget
  /** How often the stop check held the run because the findings or the number check were unfinished. Not counted in the lines above. */
  stop_holds: number
}

export interface PathOutcome {
  ok: boolean
  /** No line failed. A line for information does not count. */
  passed: boolean
  report: string
  result: PathResult | null
}

/** An earlier run of the same day, newest first. */
export interface HistoryRun {
  run_id: string
  started_at: string
  phase: string
  /** The time of day the run judged every market at, "07:45", when its record says. */
  at: string | null
}

/** What the server says of the run for the canvas: the card's head, its flow line and two totals. Every field is optional here: the canvas derives what is missing. */
interface CanvasData {
  cardHead?: string
  flow?: string
  totals?: { files?: number; sent?: number }
}

export interface RunState {
  scenario: string
  version: string
  run: RunInfo | null
  steps: RunStep[]
  canvas: CanvasData | null
  /** Where the agent stage stands on the day (runs/<day>/agent_status.json), whether or not the checks have run. */
  agent: AgentRecord
  markets: Market[]
  checks: Check[]
  totals: Totals | null
  threads: unknown[]
  findings: FindingsDoc | null
  citation_check: CitationCheck | null
  drafts: Draft[]
  explained: ExplainedItem[]
  changes: string | null
  scorecard: Scorecard | null
  /** Null on a run the judge has not graded, and on runs from before the judge existed. */
  judge: Judge | null
  /** Null when the path check has not run on this day, and on runs from before it existed. */
  path: PathResult | null
  history: HistoryRun[]
}

export interface Unchanged {
  unchanged: true
}

export interface EngineResult {
  ok: boolean
  lines: { n: number; key: string; summary: string }[]
}

export interface ScoreResult {
  ok: boolean
  report: string
  lines: ScoreLine[]
}

/** A setting the desk owns, with who set it and when. `value` is null while nobody has set it. */
export interface Setting {
  key: string
  label: string
  value: number | null
  unit?: string
  set_by: string
  set_at: string
  /** The time of the story, such as 07:46, when the server sends one. The record keeps the real time in `set_at`. */
  story_at?: string
  why: string
  file: string
}

export interface SettingBody {
  key: string
  value: number | null
  by: string
  why?: string
}

// ---- when the system runs by itself, and what waits for a person --------------------------------------
export interface ScheduleJob {
  name: string
  /** HH:MM in the schedule's time zone. */
  at: string
  steps: string[]
}

export interface ScheduledRun {
  job: string
  /** When it runs, as a UTC time. */
  at: string
  /** The same moment in the schedule's own time zone, such as "Tue 1 Dec 07:00 UTC". */
  local?: string
}

export interface Schedule {
  jobs: ScheduleJob[]
  /** The next five runs. */
  next: ScheduledRun[]
  /** True while nobody has set a schedule and the example is read in its place. */
  is_example: boolean
}

export interface ScheduleBody {
  jobs: ScheduleJob[]
  by: string
}

/** What waits for a person today: how many things, the drafts to decide, the explanations to confirm, and the next run. */
export interface Today {
  waiting: number
  drafts: { name: string }[]
  to_confirm: { item_id: string }[]
  next_run: ScheduledRun | null
}

export interface HandoverResult {
  ok: boolean
  text: string
  path: string
}

export interface DecisionBody {
  draft: string
  by: string
  decision: 'approved' | 'rejected'
  note: string
  /** The fingerprint of the text the person read. The server refuses the decision if the text changed since. */
  sha256?: string
}

export interface ConfirmationBody {
  item_id: string
  by: string
  decision: 'confirmed' | 'refused'
  note?: string
  digest: string
}

// ---- the agent and the activity -------------------------------------------------------------------
export interface AgentStatus {
  running: boolean
  scenario: string | null
  started_at: string | null
  /** How the last run ended: the exit code of the process. Null while it works, and before any run. */
  exit_code?: number | null
  duration_s?: number | null
  /** The last line the agent printed. */
  last_text?: string | null
}

export type ActivityKind =
  | 'command'
  | 'read'
  | 'search'
  | 'write'
  | 'delegate'
  | 'blocked'
  | 'say'
  | 'decision'
  | 'start'
  | 'finish'

export interface ActivityEvent {
  seq: number
  ts: string
  /** The Claude Code session that made the call, when the guard's log knows it. */
  session?: string
  /** A call the guard logged in the session of the agents' own run. The server knows that session, and marks its lines from the lead's first call. */
  run?: boolean
  /** A write the guard let through in a session where Claude Code then asks the person: the person may still have said no. */
  asked?: boolean
  source: 'hook' | 'agent' | 'engine' | 'person'
  actor: string
  kind: ActivityKind
  text: string
  detail: string | null
  blocked: boolean
  scenario: string | null
}

export interface ActivityPage {
  events: ActivityEvent[]
  next: number
}

export interface ChangeEvent {
  scenario: string
  version: string
}

/** A piece of the system itself, as `GET /api/source?path=` returns it: the repo-relative path and its lines. Only an allowlist of files can be read. */
export interface SourceFile {
  path: string
  lines: string[]
}

/** One line of the check of this machine: what was looked at, whether it is in order, and in plain words what to do when it is not. */
export interface ReadyCheck {
  key: string
  ok: boolean
  /** `ok`: in order. `fix`: the person must do something. `note`: worth knowing, nothing to do. */
  level: 'ok' | 'fix' | 'note'
  text: string
}

/** `GET /api/ready`: every check, and the one line a person pastes into the chat, "READY | ..." or "NOT READY | fix: ...". */
export interface Ready {
  checks: ReadyCheck[]
  summary: string
}

// ---- the 07:55 board: where each market stands, set by code (CONTRACT: GET /api/board?day=, POST /api/board/decision) -----
type BoardStatus = 'not_ready' | 'ready_with_exceptions' | 'not_due_yet' | 'closed'

export interface BoardBlocker {
  item: string
  text: string
  file: string
  line: number | null
  owner: string
  next_step: string
  /** What the agents wrote about it, once they have and the note has passed the number check. Null before, and while it has not passed. */
  agent_note: string | null
  /** The agents have looked into it. False while they are late, and the board says so. */
  looked_into: boolean
  /** The number check passed on this finding as it is now, so its note may be shown. The app never shows a note without it. */
  note_checked: boolean
  /** Why the note is held: its finding was written before a setting moved. Null when the note is shown or there is none. */
  note_held: string | null
  /** True when the item stops its market (a check on the desk's blocking list). False for an exception the desk wants to see. */
  blocks: boolean
}

export interface BoardMarket {
  mic: string
  name: string
  status: BoardStatus
  blockers: BoardBlocker[]
}

export interface BoardBorrow {
  bank: string
  /** "missing evidence", "completed" and so on, in the engine's words. */
  state: string
  text: string
}

export interface BoardDecision {
  market: string
  decision: 'hold' | 'trade'
  by: string
  /** The time of the story, "07:55". */
  at: string
  /** The real UTC time. It stays in the record. */
  recorded_at: string
}

/** Where the agent stage stands, from runs/<day>/agent_status.json. */
export type AgentState = 'ran' | 'off' | 'unavailable' | 'over_budget' | 'not_started'

export interface AgentRecord {
  state: AgentState
  /** One plain sentence from the server. */
  reason: string
  /** The notes are the saved run's: the person's own agents did not run. */
  saved: boolean
  /** When the record was written, in UTC, when the server says. It is the time of an attempt that is over, not of now. */
  at?: string
}

export interface Board {
  /** The time the board is for, "07:55". */
  at: string
  markets: BoardMarket[]
  borrow: BoardBorrow[]
  decisions: BoardDecision[]
  agent: AgentRecord
}

export interface BoardDecisionBody {
  market: string
  decision: 'hold' | 'trade'
  by: string
}

// ---- you and your desk: who is working, and what the role may do (CONTRACT: GET and PUT /api/desk) -----
export interface DeskPerson {
  name: string
  role: string
  /** Whether the person writes code: switches the "If you code" tasks. */
  codes: boolean
  /** The real UTC time. It stays in the record. */
  set_at: string
  /** The time of the story, such as 07:45. */
  story_at: string
}

export interface DeskRole {
  label: string
  /** What the role may decide: `approve_drafts` (AOMC) or `decide_hold_or_trade` (the execution lead). */
  may: string[]
}

export interface Desk {
  people: DeskPerson[]
  roles: Record<string, DeskRole>
}

export interface DeskBody {
  name: string
  role: string
  codes: boolean
  by: string
}

/** What has been set so far, section by section, for the Your controls panel (CONTRACT: GET /api/controls). Every part is empty until its chapter has run. */
export interface Controls {
  /** The alert levels the check treats as blocking: chapter 1. */
  alert_levels: string[]
  /** The borrow limit with whoever set it and when: `set_at` is the time of the story (07:46), `recorded_at` the real UTC time. Null until set. */
  borrow_limit: { value: number; set_by: string; set_at: string; recorded_at: string } | null
  /** The actions only a person may take, each with the hook rule and the deny rule that hold it: chapter 5. */
  locked_actions: { action: string; hook: string; deny: string }[]
  /** The owners table, route by route: chapter 6. */
  owners: { route: string; owner: string }[]
  /** Whether the answer key is written, and by whom: chapter 7. */
  answer_key: { written: boolean; by: string }
  /** The job card's deadline and who covers: chapter 8. */
  job_card: { ready_by: string; owner: string; deputy: string }
}

// ---- the terminal (CONTRACT: GET and POST /api/terminal, event: terminal) -------------------------
export interface TerminalChunk {
  seq: number
  data: string
}

/** The `terminal` event on the stream. `exited` is the exit code, set when the shell ends. */
export interface TerminalEvent extends TerminalChunk {
  exited?: number
}

/** What a page may ask the terminal to run: Claude Code. Nothing else has a name. */
export type TerminalCommand = 'claude'

export interface TerminalStatus {
  available: boolean
  running: boolean
  exit_code: number | null
  /** What the terminal runs, or ran last: Claude Code, or null for the person's own shell. */
  command: TerminalCommand | null
  pid?: number
  started_at?: string
}

export interface TerminalPage extends TerminalStatus {
  chunks: TerminalChunk[]
  next: number
}

// ---- the expected findings (the server calls the file the answer key) -------------------------------
export interface ExpectedFinding {
  name: string
  item_ids_any: string[]
  state: StateId
  blocking?: boolean
  owner_contains?: string
  must_link?: string[]
  [extra: string]: unknown
}

export interface ExpectedReview {
  item_id: string
  verdict: string
  [extra: string]: unknown
}

/** Who wrote the key and when: `story_at` is the time of the story (07:50), `at` the real UTC time. Absent on a key that ships with the repo. */
export interface AnswerKeyWritten {
  by: string
  at: string
  story_at: string
}

export interface AnswerKey {
  expected_findings: ExpectedFinding[]
  expected_reviews: ExpectedReview[]
  written: AnswerKeyWritten | null
}

