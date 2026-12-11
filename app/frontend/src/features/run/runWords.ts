import { formatUtc } from '@shared/lib/format'
import type { AgentRunRecord } from '../../api/logs'

/** When a run started, as the record has it, or null when it holds no time: the table says it is not recorded. */
export const startedWords = (run: AgentRunRecord): string | null => (run.started_at === null ? null : formatUtc(run.started_at))

/** The models a run used, in the record's order, or null when the record holds none (an empty list is no record of a model either). */
export const modelsWords = (run: AgentRunRecord): string | null => (run.models === null || run.models.length === 0 ? null : run.models.join(', '))

/** A run is told apart by when it started and its session: a record that holds neither still has a key, and the table shows it once for each time it comes. */
export const keyOfRun = (run: AgentRunRecord): string => [run.started_at, run.session_id].join(':')
