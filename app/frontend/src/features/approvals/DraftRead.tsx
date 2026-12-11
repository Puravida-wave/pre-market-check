import { JudgeNote } from '@shared/components/JudgeNote'
import { shortSha } from '@shared/lib/format'
import { Notice } from '@shared/ui/ui'
import type { ReactNode } from 'react'
import type { DecideDraft } from '../../api/morning'
import '../../components/words.css'

/**
 * The draft in full: its text (`body`: the exact text, or the box a person edits it in), the file it is, the fingerprint a decision covers, and what
 * the AI grader marked, as advice.
 */
export function DraftRead({ draft, body }: { draft: DecideDraft; body: ReactNode }) {
  return (
    <>
      {draft.state === 'changed' && draft.decision !== null && (
        <Notice tone="warn">
          <b>This decision no longer covers the text.</b> The draft changed after {draft.decision.by} decided. Read the text and decide again.
        </Notice>
      )}
      {body}
      <p className="dx-meta">
        File <span className="mono">{draft.name}</span> · fingerprint <span className="mono" title={draft.sha256}>{shortSha(draft.sha256)}</span>
      </p>
      <p className="dx-who" data-who="advice">Advice from the AI grader</p>
      <JudgeNote marks={draft.marks} judge={null} draft={draft} />
      {draft.out_of_date_note !== null && <Notice icon="refresh">{draft.out_of_date_note}</Notice>}
    </>
  )
}
