import type { Schema } from '../../api/types'

// What the tools answer, by the names of the server's document.

/** POST /checks: the checks ran, steps 1 to 6, with the server's one line for each. */
export type ChecksRun = Schema<'ChecksRan'>
/** POST /agents: the run of the agents has started in the background, with what it may use. */
export type AgentsStarted = Schema<'AgentsStarted'>
/** POST /recheck: the recheck has started in the background. */
export type RecheckStarted = Schema<'RecheckStarted'>
/** POST /tests/score: the day's run scored against its answer key. */
export type ScoreRun = Schema<'Scored'>
/** POST /tests/path: the path check over the run's log. */
export type PathRun = Schema<'PathChecked'>
/** POST /sandbox/saved-run: which files were loaded into the copy, and how the number check and the path check stood after it. */
export type SavedRun = Schema<'SavedRunLoaded'>
/** POST /sandbox/reset: the copy was made again. */
export type ResetAnswer = Schema<'SandboxMadeAgain'>
