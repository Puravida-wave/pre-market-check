import { NotRecorded } from '../../components/NotRecorded'
import { SourceButton } from '../file/SourceButton'
import type { MemoryIssue } from './types'

/** The row an approved issue came from in words, for the panel of the row, where nothing may open; or that the record names none. */
export const originWords = (issue: MemoryIssue): string | null => (issue.source === null ? null : `${issue.source.file}, line ${issue.source.line}`)

/** The row an approved issue came from, which opens as it arrived; or that the record names none. */
export function MemoryOrigin({ day, issue }: { day: string; issue: MemoryIssue }) {
  if (issue.source === null) return <NotRecorded />
  return <SourceButton day={day} file={issue.source.file} line={issue.source.line} />
}
