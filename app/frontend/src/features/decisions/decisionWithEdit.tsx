import { capital } from '@shared/lib/format'
import type { TableColumn } from '../../components/DataTable'
import { NotRecorded } from '../../components/NotRecorded'
import type { FeedbackDraft } from './types'

/** What a person decided on a draft, in the record's own word; an approval made with the person's own changes is marked "Edited". */
export const decisionWithEdit: TableColumn<FeedbackDraft> = {
  head: 'Decision',
  cell: (draft) => {
    if (draft.decision === null) return <NotRecorded />
    return <><b>{capital(draft.decision)}</b>{draft.edited && <span className="dx-edited"> · Edited</span>}</>
  },
}
