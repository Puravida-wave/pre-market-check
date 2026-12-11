import type { AgentRunRecord } from '../api/logs'
import { NOT_RECORDED } from './NotRecorded'

/** How a run ended, in the record's own word, or that it was not recorded: never a blank. */
export const outcomeWords = (run: AgentRunRecord): string => (run.outcome === null || run.outcome === '' ? NOT_RECORDED : run.outcome)
