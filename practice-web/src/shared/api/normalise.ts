import type { ActivityPage, AgentRecord, AgentState, AnswerKey, AnswerKeyWritten, CalibrationStatus, Check, CheckItem, CitationCheck, CitationFailure, CitationStatus, Confirmation, Draft, DraftFormat, DraftMarks, ExpectedFinding, ExplainedItem, ExpectedReview, FindingsDoc, HistoryRun, ItemRule, Judge, JudgeCalibration, JudgeCriterion, JudgeDraft, JudgeError, JudgeGrade, JudgeOutcome, Meta, OutOfDate, OutOfDateFinding, PathBudget, PathCheck, PathLogLine, PathOutcome, PathResult, RunInfo, RunState, RunStep, Schedule, ScheduleJob, ScheduledRun, Board, BoardBlocker, BoardBorrow, BoardDecision, BoardMarket, Controls, Desk, DeskPerson, DeskRole, Ready, ReadyCheck, Setting, SourceFile, TechnicalFailure, TerminalPage, Today, Unchanged } from './types'

// A field the server leaves out must not take a screen down. What comes back from /api/runs/{scenario} is
// made whole here: a list that is missing is an empty list, and a block that is missing is null.
// Nothing is invented. A missing number stays missing.

const list = <T,>(value: unknown): T[] => (Array.isArray(value) ? (value as T[]) : [])
const text = (value: unknown, fallback = ''): string => (typeof value === 'string' ? value : fallback)
const obj = <T extends object>(value: unknown): T | null => (typeof value === 'object' && value !== null && !Array.isArray(value) ? (value as T) : null)
const count = (value: unknown): number => (typeof value === 'number' && Number.isFinite(value) ? value : 0)
const orNull = (value: unknown): number | null => (typeof value === 'number' && Number.isFinite(value) ? value : null)
/** A list of objects: an entry that is not one is left out, so a bad entry cannot take the screen down. */
const items = <T extends object>(value: unknown): T[] => list<T>(value).filter((x) => obj(x))

const ids = (value: unknown): CheckItem['ids'] => {
  const found = obj<Record<string, unknown>>(value) ?? {}
  return Object.fromEntries(Object.entries(found).map(([key, v]) => [key, list<unknown>(v).filter((x): x is string => typeof x === 'string')]))
}

const rule = (value: unknown): ItemRule | null => {
  const r = obj<Partial<ItemRule>>(value)
  return r && typeof r.name === 'string' ? { name: r.name, inputs: obj<Record<string, unknown>>(r.inputs) ?? {} } : null
}

function check(raw: Check): Check {
  const items = list<CheckItem>(raw.items).map((i): CheckItem => ({ ...i, evidence: list<CheckItem['evidence'][number]>(i.evidence), observed: text(i.observed), rule: rule(i.rule), incident: i.incident === true, ids: ids(i.ids) }))
  return { ...raw, name: text(raw.name), stream: text(raw.stream), summary: text(raw.summary), items }
}

/** What an approval made while the number check was out of date says: the settings that moved and the items that no longer matched. Nothing when it says neither. */
function decisionOutOfDate(raw: unknown): NonNullable<Draft['decision']>['out_of_date'] {
  const o = obj<{ settings?: unknown; items?: unknown }>(raw)
  const settings = list<unknown>(o?.settings).filter((x): x is string => typeof x === 'string')
  const items = list<unknown>(o?.items).filter((x): x is string => typeof x === 'string')
  return settings.length || items.length ? { settings, items } : undefined
}

function draft(raw: Draft): Draft {
  const decision = obj<NonNullable<Draft['decision']>>(raw.decision)
  const behind = decision ? decisionOutOfDate(decision.out_of_date) : undefined
  return {
    ...raw,
    owner: text(raw.owner),
    text: text(raw.text),
    sha256: text(raw.sha256),
    decision: decision ? { ...decision, by: text(decision.by), role: text(decision.role), note: text(decision.note), at: text(decision.at), story_at: text(decision.story_at), standing: decision.standing ?? 'current', out_of_date: behind } : null,
    marks: draftMarks(raw.marks),
    blocked: list<string>(raw.blocked),
    out_of_date_detail: list<unknown>(raw.out_of_date_detail).filter((x): x is string => typeof x === 'string'),
    out_of_date_note: typeof raw.out_of_date_note === 'string' && raw.out_of_date_note ? raw.out_of_date_note : null,
  }
}

function explainedItem(raw: ExplainedItem): ExplainedItem {
  const c = obj<Confirmation>(raw.confirmation)
  return {
    ...raw,
    item_id: text(raw.item_id),
    engine_state: text(raw.engine_state),
    finding_id: typeof raw.finding_id === 'string' ? raw.finding_id : null,
    explanation: text(raw.explanation),
    citations: list(raw.citations),
    digest: text(raw.digest),
    // A decision that does not say it is current is not counted as one.
    confirmation: c ? { ...c, by: text(c.by), role: text(c.role), at: text(c.at), story_at: text(c.story_at), note: text(c.note), current: c.current === true } : null,
  }
}

function findings(raw: unknown): FindingsDoc | null {
  const doc = obj<FindingsDoc>(raw)
  if (!doc) return null
  return { ...doc, findings: list<FindingsDoc['findings'][number]>(doc.findings).map((f) => ({ ...f, citations: list(f.citations) })) }
}

// ---- the AI judge. A run from before the judge has neither key: both are null. -------------------------------------
const calibrationStatus = (value: unknown): CalibrationStatus => (value === 'calibrated' || value === 'below_threshold' ? value : 'uncalibrated')

function judgeCalibration(raw: unknown): JudgeCalibration {
  const c = obj<Partial<JudgeCalibration>>(raw) ?? {}
  return { ...c, status: calibrationStatus(c.status), overall_agreement: orNull(c.overall_agreement), labelled_drafts: count(c.labelled_drafts), checked_at: typeof c.checked_at === 'string' ? c.checked_at : null, reason: text(c.reason) }
}

function judgeGrade(raw: JudgeGrade): JudgeGrade {
  const v = obj<Partial<JudgeGrade['votes']>>(raw.votes) ?? {}
  const votes = { pass: count(v.pass), fail: count(v.fail) }
  return {
    ...raw,
    id: text(raw.id),
    // A verdict the app does not know is read as split, which asks a person to look. It is never read as a pass.
    verdict: raw.verdict === 'pass' || raw.verdict === 'fail' ? raw.verdict : 'split',
    votes,
    unanimous: typeof raw.unanimous === 'boolean' ? raw.unanimous : votes.pass === 0 || votes.fail === 0,
    reason: text(raw.reason),
    quote: text(raw.quote),
  }
}

function judgeDraft(raw: JudgeDraft): JudgeDraft {
  const results = items<JudgeGrade>(raw.results).map(judgeGrade)
  return {
    ...raw,
    name: text(raw.name),
    sha256: text(raw.sha256),
    status: raw.status === 'error' ? 'error' : 'graded',
    results,
    passed_all: typeof raw.passed_all === 'boolean' ? raw.passed_all : results.length > 0 && results.every((r) => r.verdict === 'pass'),
    errors: items<JudgeError>(raw.errors).map((e) => ({ ...e, class: text(e.class), message: text(e.message) })),
  }
}

/** What the judge kept beside one draft. Null for a draft it has not marked. */
function draftMarks(raw: unknown): DraftMarks | null {
  const m = obj<Partial<DraftMarks> & { draft?: unknown }>(raw)
  if (!m) return null
  const d = judgeDraft({ ...m, name: text(m.draft) } as JudgeDraft)
  return { sha256: d.sha256, status: d.status, results: d.results, passed_all: d.passed_all, errors: d.errors }
}

function judge(raw: unknown): Judge | null {
  const j = obj<Partial<Judge>>(raw)
  if (!j) return null
  const s = obj<Partial<Judge['summary']>>(j.summary) ?? {}
  const u = obj<Partial<Judge['usage']>>(j.usage) ?? {}
  return {
    ...j,
    scenario: text(j.scenario),
    judged_at: text(j.judged_at),
    backend: text(j.backend),
    model: text(j.model),
    runs: count(j.runs),
    rubric_version: text(j.rubric_version),
    rubric_sha256: text(j.rubric_sha256),
    prompt_sha256: text(j.prompt_sha256),
    calibration: judgeCalibration(j.calibration),
    criteria: items<JudgeCriterion>(j.criteria).map((c) => ({ ...c, id: text(c.id), question: text(c.question) })),
    drafts: items<JudgeDraft>(j.drafts).map(judgeDraft),
    summary: { drafts: count(s.drafts), graded: count(s.graded), passed_all: count(s.passed_all), failed: count(s.failed), errors: count(s.errors), split: count(s.split) },
    usage: { requests: count(u.requests), input_tokens: count(u.input_tokens), output_tokens: count(u.output_tokens) },
  }
}

export function normaliseJudgeOutcome(raw: unknown): JudgeOutcome {
  const o = obj<Partial<JudgeOutcome>>(raw) ?? {}
  return { ...o, ok: o.ok !== false, passed: o.passed === true, report: text(o.report), result: judge(o.result) }
}

// ---- the path check. A run from before it existed has no `path`: it is null. --------------------------------------
const textOrNull = (v: unknown): string | null => (typeof v === 'string' ? v : null)

function pathLine(raw: PathLogLine): PathLogLine {
  return {
    ...raw, line: count(raw.line), ts: text(raw.ts), tool: text(raw.tool), summary: text(raw.summary), path: text(raw.path), blocked: raw.blocked === true,
    reason: text(raw.reason), session: textOrNull(raw.session), session_id: textOrNull(raw.session_id), agent: textOrNull(raw.agent), agent_type: text(raw.agent_type),
  }
}

function pathCheck(raw: PathCheck): PathCheck {
  // Anything that is not a clear pass or fail is information. It is never read as a pass.
  return { ...raw, id: text(raw.id), label: text(raw.label), passed: raw.passed === true ? true : raw.passed === false ? false : null, detail: text(raw.detail), evidence: items<PathLogLine>(raw.evidence).map(pathLine) }
}

function pathBudget(raw: unknown): PathBudget {
  const b = obj<Partial<PathBudget>>(raw) ?? {}
  return {
    ...b,
    tool_calls: count(b.tool_calls), max_tool_calls: count(b.max_tool_calls), minutes: count(b.minutes), max_minutes: count(b.max_minutes), max_repeats: count(b.max_repeats),
    repeats: items<PathBudget['repeats'][number]>(b.repeats).map((r) => ({ ...r, tool: text(r.tool), summary: text(r.summary), count: count(r.count) })),
  }
}

function pathResult(raw: unknown): PathResult | null {
  const p = obj<Partial<PathResult>>(raw)
  if (!p) return null
  const checks = items<PathCheck>(p.checks).map(pathCheck)
  const lines = list<unknown>(p.log_lines)
  return {
    ...p,
    scenario: text(p.scenario),
    session: text(p.session),
    session_rule: text(p.session_rule),
    from: typeof p.from === 'string' ? p.from : null,
    to: typeof p.to === 'string' ? p.to : null,
    checked_at: text(p.checked_at),
    calls: count(p.calls),
    sessions_for_day: count(p.sessions_for_day),
    log_lines: [count(lines[0]), count(lines[1])],
    checks,
    summary: { passed: checks.filter((c) => c.passed === true).length, failed: checks.filter((c) => c.passed === false).length, informational: checks.filter((c) => c.passed === null).length },
    blocked_calls: items<PathLogLine>(p.blocked_calls).map(pathLine),
    budget: pathBudget(p.budget),
    stop_holds: count(p.stop_holds),
  }
}

export function normalisePathOutcome(raw: unknown): PathOutcome {
  const o = obj<Partial<PathOutcome>>(raw) ?? {}
  return { ...o, ok: o.ok !== false, passed: o.passed === true, report: text(o.report), result: pathResult(o.result) }
}

// ---- the number check: pass, fail, or out of date --------------------------------------------------------------------
const CITATION_STATUS: CitationStatus[] = ['pass', 'fail', 'out_of_date']

function outOfDate(raw: unknown): OutOfDate | null {
  const o = obj<Partial<OutOfDate>>(raw)
  if (!o) return null
  return {
    sentence: text(o.sentence),
    settings: list<unknown>(o.settings).filter((x): x is string => typeof x === 'string'),
    findings: items<OutOfDateFinding>(o.findings).map((f) => ({ finding_id: text(f.finding_id), item_ids: list<unknown>(f.item_ids).filter((x): x is string => typeof x === 'string'), owners: list<unknown>(f.owners).filter((x): x is string => typeof x === 'string' && x !== ''), problems: list<unknown>(f.problems).filter((x): x is string => typeof x === 'string') })),
    new_items: list<unknown>(o.new_items).filter((x): x is string => typeof x === 'string'),
    new_item_links: Object.fromEntries(Object.entries(obj<Record<string, unknown>>(o.new_item_links) ?? {}).map(([item, link]): [string, { owners: string[] }] => [item, { owners: list<unknown>(obj<{ owners?: unknown }>(link)?.owners).filter((x): x is string => typeof x === 'string' && x !== '') }]).filter(([, link]) => link.owners.length > 0)),
  }
}

function citationCheck(raw: unknown): CitationCheck | null {
  const c = obj<Partial<CitationCheck>>(raw)
  if (!c) return null
  const n = obj<Record<string, unknown>>(c.counts) ?? {}
  // A result that does not say which of the three it is counts as a fail unless it says ok: never as a pass by omission.
  const status = CITATION_STATUS.find((s) => s === c.status) ?? (c.ok === true ? 'pass' : 'fail')
  return {
    ok: status === 'pass',
    status,
    out_of_date: outOfDate(c.out_of_date),
    counts: {
      findings: count(n.findings), reviewed: count(n.reviewed), citations_checked: count(n.citations_checked), citations_resolved: count(n.citations_resolved),
      items_requiring_coverage: count(n.items_requiring_coverage), items_uncovered: count(n.items_uncovered), explained_by_agent: count(n.explained_by_agent),
      routed_by_agent: count(n.routed_by_agent), texts_with_numbers_checked: count(n.texts_with_numbers_checked), numbers_not_in_sources: count(n.numbers_not_in_sources),
      findings_not_in_format: count(n.findings_not_in_format), findings_out_of_date: count(n.findings_out_of_date),
    },
    failures: items<CitationFailure>(c.failures).map((f) => ({ rule: typeof f.rule === 'number' ? f.rule : text(f.rule), where: text(f.where), message: text(f.message) })),
    technical_failures: items<TechnicalFailure>(c.technical_failures).map((t) => ({ finding_id: text(t.finding_id), skill: typeof t.skill === 'string' ? t.skill : null, problems: list<unknown>(t.problems).filter((x): x is string => typeof x === 'string') })),
    draft_format: items<DraftFormat>(c.draft_format).map((d) => ({ draft: text(d.draft), problems: list<unknown>(d.problems).filter((x): x is string => typeof x === 'string') })),
  }
}

function runInfo(raw: unknown): RunInfo | null {
  const r = obj<Partial<RunInfo>>(raw)
  if (!r) return null
  return { ...r, run_id: text(r.run_id), phase: text(r.phase), at: typeof r.at === 'string' ? r.at : null, clock_utc: typeof r.clock_utc === 'string' ? r.clock_utc : null, started_at: text(r.started_at), rules_version: text(r.rules_version), settings_fingerprint: text(r.settings_fingerprint) }
}

const historyRun = (h: HistoryRun): HistoryRun => ({ run_id: text(h.run_id), started_at: text(h.started_at), phase: text(h.phase), at: typeof h.at === 'string' && h.at ? h.at : null })

const AGENT_STATES: AgentState[] = ['ran', 'off', 'unavailable', 'over_budget', 'not_started']

/** What the server says of the agent stage. A state the app does not know is read as unavailable: it never reads as "ran". */
function agentRecord(raw: unknown): AgentRecord {
  const a = obj<Partial<AgentRecord>>(raw) ?? {}
  return { state: AGENT_STATES.find((s) => s === a.state) ?? 'unavailable', reason: text(a.reason), saved: a.saved === true, ...(typeof a.at === 'string' && a.at ? { at: a.at } : {}) }
}

export function normaliseRun(raw: unknown): RunState | Unchanged {
  const r = obj<Partial<RunState> & { unchanged?: boolean }>(raw) ?? {}
  if (r.unchanged === true) return { unchanged: true }
  const scorecard = obj<NonNullable<RunState['scorecard']>>(r.scorecard)
  return {
    scenario: text(r.scenario),
    version: text(r.version),
    run: runInfo(r.run),
    steps: list<RunStep>(r.steps),
    canvas: obj<NonNullable<RunState['canvas']>>(r.canvas),
    agent: agentRecord(r.agent),
    markets: list(r.markets),
    checks: list<Check>(r.checks).map(check),
    totals: obj<NonNullable<RunState['totals']>>(r.totals),
    threads: list(r.threads),
    findings: findings(r.findings),
    citation_check: citationCheck(r.citation_check),
    drafts: list<Draft>(r.drafts).map(draft),
    explained: list<ExplainedItem>(r.explained).map(explainedItem),
    changes: typeof r.changes === 'string' ? r.changes : null,
    scorecard: scorecard ? { text: text(scorecard.text), lines: list(scorecard.lines) } : null,
    judge: judge(r.judge),
    path: pathResult(r.path),
    history: items<HistoryRun>(r.history).map(historyRun),
  }
}

export function normaliseMeta(raw: unknown): Meta {
  const m = obj<Partial<Meta>>(raw) ?? {}
  const w = obj<Partial<Meta['workflow']>>(m.workflow) ?? {}
  return {
    workflow: { blocks: list(w.blocks), steps: list(w.steps) },
    card: obj<Record<string, unknown>>(m.card) ?? {},
    scenarios: items<Meta['scenarios'][number]>(m.scenarios).map((s) => ({ name: text(s.name), about: text(s.about), trading_date: typeof s.trading_date === 'string' ? s.trading_date : null, csv_files: Number(s.csv_files) || 0 })),
    practice_day: text(m.practice_day, 'practice'),
    clock_utc: typeof m.clock_utc === 'string' && m.clock_utc ? m.clock_utc : null,
    owners: list<unknown>(m.owners).filter((o): o is string => typeof o === 'string' && o !== ''),
    states: list<unknown>(m.states).filter((o): o is string => typeof o === 'string' && o !== ''),
  }
}

/** A setting nobody has set has a null value and no name beside it. A value that is not a number is read as not set. */
function setting(raw: Setting): Setting {
  return { ...raw, key: text(raw.key), label: text(raw.label), value: orNull(raw.value), set_by: text(raw.set_by), set_at: text(raw.set_at), ...(typeof raw.story_at === 'string' && raw.story_at ? { story_at: raw.story_at } : {}), why: text(raw.why), file: text(raw.file) }
}

export function normaliseSetting(raw: unknown): Setting {
  return setting((obj<Setting>(raw) ?? {}) as Setting)
}

export function normaliseSettings(raw: unknown): Setting[] {
  return items<Setting>(obj<{ settings?: unknown }>(raw)?.settings).map(setting)
}

const scheduledRun = (raw: ScheduledRun): ScheduledRun => ({ ...raw, job: text(raw.job), at: text(raw.at), local: typeof raw.local === 'string' ? raw.local : undefined })

export function normaliseSchedule(raw: unknown): Schedule {
  const s = obj<Partial<Schedule>>(raw) ?? {}
  return {
    jobs: items<ScheduleJob>(s.jobs).map((j) => ({ ...j, name: text(j.name), at: text(j.at), steps: list<string>(j.steps) })),
    next: items<ScheduledRun>(s.next).map(scheduledRun),
    is_example: s.is_example === true,
  }
}

export function normaliseToday(raw: unknown): Today {
  const t = obj<Partial<Today>>(raw) ?? {}
  const next = obj<ScheduledRun>(t.next_run)
  const drafts = items<Today['drafts'][number]>(t.drafts).map((d) => ({ ...d, name: text(d.name) }))
  const toConfirm = items<Today['to_confirm'][number]>(t.to_confirm).map((e) => ({ ...e, item_id: text(e.item_id) }))
  return { waiting: typeof t.waiting === 'number' ? t.waiting : drafts.length + toConfirm.length, drafts, to_confirm: toConfirm, next_run: next ? scheduledRun(next) : null }
}

export function normaliseActivity(raw: unknown): ActivityPage {
  const page = obj<Partial<ActivityPage>>(raw) ?? {}
  return { events: list(page.events), next: typeof page.next === 'number' ? page.next : 0 }
}

export function normaliseAnswerKey(raw: unknown): AnswerKey {
  const k = obj<Partial<AnswerKey>>(raw) ?? {}
  const written = obj<AnswerKeyWritten>(k.written)
  return {
    expected_findings: list<ExpectedFinding>(k.expected_findings).map((f) => ({ ...f, name: text(f.name), item_ids_any: list<string>(f.item_ids_any), state: f.state ?? 'discrepancy' })),
    expected_reviews: list<ExpectedReview>(k.expected_reviews).map((r) => ({ ...r, item_id: text(r.item_id), verdict: text(r.verdict) })),
    written: written ? { by: text(written.by), at: text(written.at), story_at: text(written.story_at) } : null,
  }
}

export function normaliseReady(raw: unknown): Ready {
  const r = obj<Partial<Ready>>(raw) ?? {}
  const levels = ['ok', 'fix', 'note']
  return {
    checks: list<Partial<ReadyCheck>>(r.checks).map((c) => {
      const level = levels.includes(c.level as string) ? (c.level as ReadyCheck['level']) : c.ok === false ? 'fix' : 'ok'
      return { key: text(c.key), ok: level === 'ok', level, text: text(c.text) }
    }),
    summary: text(r.summary),
  }
}

const BOARD_STATUS = ['not_ready', 'ready_with_exceptions', 'not_due_yet', 'closed']

export function normaliseBoard(raw: unknown): Board {
  const b = obj<Partial<Board>>(raw) ?? {}
  return {
    at: text(b.at),
    markets: list<Partial<BoardMarket>>(b.markets).map((m) => ({
      mic: text(m.mic), name: text(m.name, text(m.mic)), status: BOARD_STATUS.includes(m.status as string) ? (m.status as BoardMarket['status']) : 'not_due_yet',
      blockers: list<Partial<BoardBlocker>>(m.blockers).map((k) => ({
        item: text(k.item), text: text(k.text), file: text(k.file), line: orNull(k.line), owner: text(k.owner), next_step: text(k.next_step),
        agent_note: typeof k.agent_note === 'string' && k.agent_note ? k.agent_note : null, looked_into: k.looked_into === true, note_checked: k.note_checked === true,
        note_held: typeof k.note_held === 'string' && k.note_held ? k.note_held : null, blocks: k.blocks === true,
      })),
    })),
    borrow: list<Partial<BoardBorrow>>(b.borrow).map((r) => ({ bank: text(r.bank), state: text(r.state), text: text(r.text) })),
    decisions: list<Partial<BoardDecision>>(b.decisions).flatMap((d) => (d.decision === 'hold' || d.decision === 'trade' ? [{ market: text(d.market), decision: d.decision, by: text(d.by), at: text(d.at), recorded_at: text(d.recorded_at) }] : [])),
    agent: agentRecord(b.agent),
  }
}

export function normaliseDesk(raw: unknown): Desk {
  const d = obj<Partial<Desk>>(raw) ?? {}
  const roles = obj<Record<string, Partial<DeskRole>>>(d.roles) ?? {}
  return {
    people: list<Partial<DeskPerson>>(d.people).map((p) => ({ name: text(p.name), role: text(p.role), codes: p.codes === true, set_at: text(p.set_at), story_at: text(p.story_at) })),
    roles: Object.fromEntries(Object.entries(roles).map(([id, r]) => [id, { label: text(r?.label, id), may: list<unknown>(r?.may).filter((m): m is string => typeof m === 'string') }])),
  }
}

/** What the controls panel shows, as the server sends it. Each part is empty or null until its chapter has run. */
export function normaliseControls(raw: unknown): Controls {
  const c = obj<Record<string, unknown>>(raw) ?? {}
  const limit = obj<Record<string, unknown>>(c.borrow_limit)
  const key = obj<Record<string, unknown>>(c.answer_key)
  const card = obj<Record<string, unknown>>(c.job_card) ?? {}
  const value = limit ? orNull(limit.value) : null
  return {
    alert_levels: list<unknown>(c.alert_levels).filter((l): l is string => typeof l === 'string'),
    borrow_limit: limit && value !== null ? { value, set_by: text(limit.set_by), set_at: text(limit.set_at), recorded_at: text(limit.recorded_at) } : null,
    locked_actions: items<Record<string, unknown>>(c.locked_actions).map((a) => ({ action: text(a.action), hook: text(a.hook), deny: text(a.deny) })),
    owners: items<Record<string, unknown>>(c.owners).map((o) => ({ route: text(o.route), owner: text(o.owner) })),
    answer_key: { written: key?.written === true, by: text(key?.by) },
    job_card: { ready_by: text(card.ready_by), owner: text(card.owner), deputy: text(card.deputy) },
  }
}

export function normaliseSource(raw: unknown, path: string): SourceFile {
  const s = obj<Partial<SourceFile>>(raw) ?? {}
  return { path: typeof s.path === 'string' ? s.path : path, lines: list<unknown>(s.lines).filter((l): l is string => typeof l === 'string') }
}

export function normaliseTerminal(raw: unknown): TerminalPage {
  const t = obj<Partial<TerminalPage>>(raw) ?? {}
  return {
    available: t.available !== false,
    running: Boolean(t.running),
    exit_code: typeof t.exit_code === 'number' ? t.exit_code : null,
    command: t.command === 'claude' ? 'claude' : null,
    ...(typeof t.pid === 'number' ? { pid: t.pid } : {}),
    ...(typeof t.started_at === 'string' ? { started_at: t.started_at } : {}),
    chunks: list<TerminalPage['chunks'][number]>(t.chunks).filter((c) => typeof c.seq === 'number' && typeof c.data === 'string'),
    next: typeof t.next === 'number' ? t.next : 0,
  }
}
