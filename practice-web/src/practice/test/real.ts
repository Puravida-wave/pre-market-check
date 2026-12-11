// What the server really sent on the practice morning, kept by `npm run fixtures` (scripts/captureFixtures.mjs) and read here through the same
// normalisers the app uses. Nothing in src/test/real is written by hand: when the server's shapes change, capture again and the tests say what moved.
import type { Board, Controls, Desk, RunState, Setting } from '../../shared/api/types'
import { normaliseActivity, normaliseAnswerKey, normaliseBoard, normaliseControls, normaliseDesk, normaliseMeta, normalisePathOutcome, normaliseRun, normaliseSettings } from '../../shared/api/normalise'
import activity from './real/activity.json'
import answerKey from './real/answer-key.json'
import boardChecks from './real/board-checks.json'
import boardDecided from './real/board-decided.json'
import boardNoRun from './real/board-no-run.json'
import boardOutOfDate from './real/board-out-of-date.json'
import boardSaved from './real/board-saved.json'
import boardSavedOutOfDate from './real/board-saved-out-of-date.json'
import board1415 from './real/board-1415.json'
import confirmation from './real/confirmation.json'
import controlsChapters from './real/controls-chapters.json'
import controlsEmpty from './real/controls-empty.json'
import controlsEnd from './real/controls-end.json'
import controlsLimit from './real/controls-limit.json'
import deskEmpty from './real/desk-empty.json'
import desk from './real/desk.json'
import errorDraftChanged from './real/error-draft-changed.json'
import errorNothingToDecide from './real/error-nothing-to-decide.json'
import errorOnlyYourOwnRole from './real/error-only-your-own-role.json'
import errorRoleHold from './real/error-role-hold.json'
import handover from './real/handover.json'
import meta from './real/meta.json'
import path from './real/path.json'
import run1415 from './real/run-1415.json'
import runChecks from './real/run-checks.json'
import runConfirmed from './real/run-confirmed.json'
import runExplained from './real/run-explained.json'
import runJudged from './real/run-judged.json'
import runNone from './real/run-none.json'
import runOutOfDate from './real/run-out-of-date.json'
import runScoredOutOfDate from './real/run-scored-out-of-date.json'
import runSaved from './real/run-saved.json'
import runDecidedOutOfDate from './real/run-decided-out-of-date.json'
import runHeartbeatChanged from './real/run-heartbeat-changed.json'
import runHeartbeatRestored from './real/run-heartbeat-restored.json'
import runSavedOutOfDate from './real/run-saved-out-of-date.json'
import settings from './real/settings.json'
import settingsEmpty from './real/settings-empty.json'
import useSaved from './real/use-saved.json'
import useSavedOutOfDate from './real/use-saved-out-of-date.json'

const run = (raw: unknown): RunState => normaliseRun(raw) as RunState

/** The error body the server sent: `{error: {code, message}}`. */
const failure = (raw: { error: { code: string; message: string } }) => raw.error

export const real = {
  meta: normaliseMeta(meta),
  /** The practice morning before anything has run, and then each state it reached, in the order a room reaches them. */
  run: {
    none: run(runNone),
    /** The checks at 07:45, no limit set, no agent. */
    checks: run(runChecks),
    /** The saved run loaded over the checks: the number check passes, the path check fails one line on purpose. */
    saved: run(runSaved),
    /** The saved run with a draft approved, an answer key written, a score and the judge's marks. */
    judged: run(runJudged),
    /** A limit set, the rule built, the checks run again: the findings were written under other settings. */
    outOfDate: run(runOutOfDate),
    /** The limit set and the rule built first, then the saved run loaded: out of date at once, for two findings. */
    savedLate: run(runSavedOutOfDate),
    /** The same morning, scored while two findings are out of date: the scorer counts that line as out of date, not as a miss. */
    scoredLate: run(runScoredOutOfDate),
    /** The saved run loaded after the limit was set, with a draft that carries none of the out of date findings approved: the record says so. */
    decidedLate: run(runDecidedOutOfDate),
    /** Chapter 6's exercise: the limit set after the saved run, the London heartbeat changed to 0.5, the number check run. */
    heartbeatChanged: run(runHeartbeatChanged),
    /** The same morning with the heartbeat put back and the number check run again. */
    heartbeatRestored: run(runHeartbeatRestored),
    /** One finding of the saved run called a known explanation: a downgrade nobody has answered. */
    explained: run(runExplained),
    /** The same downgrade, confirmed by a named person in their saved role. */
    confirmed: run(runConfirmed),
    /** The checks again at 14:15: the latest run. */
    at1415: run(run1415),
  },
  board: {
    checks: normaliseBoard(boardChecks) as Board,
    saved: normaliseBoard(boardSaved) as Board,
    savedLate: normaliseBoard(boardSavedOutOfDate) as Board,
    decided: normaliseBoard(boardDecided) as Board,
    outOfDate: normaliseBoard(boardOutOfDate) as Board,
    at1415: normaliseBoard(board1415) as Board,
  },
  controls: {
    empty: normaliseControls(controlsEmpty) as Controls,
    limit: normaliseControls(controlsLimit) as Controls,
    end: normaliseControls(controlsEnd) as Controls,
  },
  desk: { empty: normaliseDesk(deskEmpty) as Desk, saved: normaliseDesk(desk) as Desk },
  settings: { empty: normaliseSettings(settingsEmpty) as Setting[], set: normaliseSettings(settings) as Setting[] },
  answerKey: normaliseAnswerKey(answerKey),
  /** What the path check answered over the saved run's calls. */
  path: normalisePathOutcome(path),
  activity: normaliseActivity(activity),
  handover: handover as { ok: boolean; text: string; path: string },
  /** What the server said when it refused, in its own words. */
  errors: {
    noRun: failure(boardNoRun as never),
    roleHold: failure(errorRoleHold as never),
    draftChanged: failure(errorDraftChanged as never),
    nothingToDecide: failure(errorNothingToDecide as never),
    onlyYourOwnRole: failure(errorOnlyYourOwnRole as never),
  },
  /** The raw answers, for the tests of the normalisers. */
  raw: { board: boardChecks, boardSaved, controls: controlsChapters, answerKey, useSaved, useSavedLate: useSavedOutOfDate, confirmation },
}
