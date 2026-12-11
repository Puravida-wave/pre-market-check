import { Button } from '@shared/ui/ui'
import { useState } from 'react'
import { useOpenDay } from '../api/meta'
import { useSending } from '../api/sending'
import type { Schema } from '../api/types'
import type { Deciding } from '../lib/useDecision'
import { DecisionForm } from './DecisionForm'
import { StoryTime } from './StoryTime'
import { WhoSaid } from './WhoSaid'

/** The most characters a note keeps (docs/dashboard/contract.md, POST /notes). The box stops the typing there; the server's own sentence still refuses more. */
const NOTE_MAX = 500

/** What a note is about: a market (its mic), an item of the run (its id) or a draft (its name as To decide shows it). */
export type NoteAbout = Schema<'NoteAbout'>

/** What a note is called in the form, by what it is about. */
const ABOUT_WORDS: Record<NoteAbout['kind'], string> = { market: 'market', item: 'item', draft: 'draft' }

/**
 * A note on a market, an item or a draft, under the person's own name (POST /notes). It is written where the thing is, never in a dialog of its own.
 * A refusal is shown as the server words it, and what was typed stays. The note that was kept stays under the box with its name, role and time, and
 * Record lists it. Notes never reach the agents by themselves: a note is the desk's own words.
 */
export function NoteBox({ about }: { about: NoteAbout }) {
  const day = useOpenDay()
  const [writing, setWriting] = useState(false)
  const [kept, setKept] = useState<Schema<'Note'> | null>(null)
  const note = useSending<{ by: string; text: string }>(async (api, { by, text }) => {
    const done = await api.post('/api/notes', { body: { day, about, text, by } })
    setKept(done.note)
  })
  const deciding: Deciding = {
    sending: note.sending,
    refusal: note.refusal,
    unavailable: undefined,
    send: (by, text) => note.send({ by, text }),
    close: () => {
      note.reset()
      setWriting(false)
    },
  }
  if (writing) {
    return (
      <DecisionForm
        action="Add the note"
        tone="primary"
        record="Nothing is sent. Your note goes on the day's record under your name, with what it is about."
        ask={{ label: `Your note (1 to ${NOTE_MAX} characters)`, required: 'Write the note first.', most: NOTE_MAX }}
        decision={deciding}
      >
        <h3 className="mini-h">A note on the {ABOUT_WORDS[about.kind]} {about.id}</h3>
      </DecisionForm>
    )
  }
  return (
    <div className="dx-actions">
      <Button small onClick={() => setWriting(true)}>Add a note</Button>
      {kept !== null && (
        <p role="status" className="dx-meta">
          Your note: {kept.text} · <WhoSaid by={kept.by} role={kept.role} />, <StoryTime at={kept.at} />
        </p>
      )}
    </div>
  )
}
