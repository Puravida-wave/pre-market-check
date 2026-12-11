import { NotRecorded } from '../../components/NotRecorded'
import { hrefOf } from '../../lib/hash'
import type { FeedbackNote } from './types'

/** Where a note's subject is read: a market and an item on Today, a draft on To decide. A note that names none says so. */
export function NoteWhere({ about }: { about: FeedbackNote['about'] }) {
  if (about === null) return <NotRecorded />
  return about.kind === 'draft'
    ? <a href={hrefOf('to-decide')}>Open on To decide</a>
    : <a href={hrefOf('today')}>Open on Today</a>
}
