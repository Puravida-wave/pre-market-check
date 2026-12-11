import { NOT_RECORDED } from '../../components/NotRecorded'
import { RecordPart } from '../../components/RecordPart'
import { Said } from '../../components/Said'
import { NoteWhere } from './NoteWhere'
import { byColumn, whenColumn } from './recordColumns'
import type { Feedback, FeedbackNote } from './types'

/** What a note is about, in words: a market, an item or a draft, and which; null when the record names none. */
const KIND_WORDS = { market: 'Market', item: 'Item', draft: 'Draft' } as const
const aboutWords = ({ about }: FeedbackNote): string | null => (about === null ? null : `${KIND_WORDS[about.kind]} ${about.id}`)

/**
 * The desk's feedback: every note a person left on a market, an item or a draft, newest first as the server keeps them, 25 to a page, in their exact words
 * under their own name, with the link to where the subject is. Notes never reach the agents by themselves.
 */
export function NotesPart({ feedback }: { feedback: Feedback }) {
  return (
    <RecordPart<FeedbackNote>
      title="Feedback"
      note="The desk's own notes. They never reach the agents by themselves."
      part="notes"
      rows={feedback.notes}
      none="No note is on record."
      problems={feedback.problems}
      keyOf={(note) => String(note.id)}
      opens={{ title: (note) => aboutWords(note) ?? NOT_RECORDED }}
      columns={[
        { head: 'About', names: true, cell: (note) => <Said words={aboutWords(note)} /> },
        { head: 'Their words', cell: (note) => <Said words={note.text} /> },
        byColumn,
        whenColumn,
        { head: 'Where', panel: false, cell: (note) => <NoteWhere about={note.about} /> },
      ]}
    />
  )
}
