import { capital } from '@shared/lib/format'
import type { TableColumn } from '../../components/DataTable'
import { NotRecorded } from '../../components/NotRecorded'
import { Said } from '../../components/Said'
import { StoryTime } from '../../components/StoryTime'
import { WhoSaid } from '../../components/WhoSaid'

/** What every record of a decision holds, whatever it was on. A field the record did not keep is null, and the page says so. */
interface Decided {
  decision: string | null
  by: string | null
  role: string | null
  at: string | null
  story_at?: string
}

/** What a person decided, in the record's own word: approved, rejected, confirmed, refused, hold or trade. */
export const decisionColumn: TableColumn<Pick<Decided, 'decision'>> = {
  head: 'Decision',
  cell: (row) => (row.decision === null ? <NotRecorded /> : <b>{capital(row.decision)}</b>),
}

/** Who decided: the name, and the role as the desk names it, or that none was saved. */
export const byColumn: TableColumn<Pick<Decided, 'by' | 'role'>> = {
  head: 'By',
  cell: (row) => (row.by === null ? <NotRecorded /> : <WhoSaid by={row.by} role={row.role} />),
}

/** When, the real time first and the story's after it. */
export const whenColumn: TableColumn<Pick<Decided, 'at' | 'story_at'>> = { head: 'When', cell: (row) => <StoryTime story={row.story_at} at={row.at} /> }

/** The person's own words, exactly as written, or that none were written, or that the record kept none. */
export const wordsColumn: TableColumn<{ note: string | null }> = {
  head: 'Their words',
  cell: (row) => (row.note !== null && row.note.trim() === '' ? <span className="dx-none">No reason was written.</span> : <Said words={row.note} />),
}
