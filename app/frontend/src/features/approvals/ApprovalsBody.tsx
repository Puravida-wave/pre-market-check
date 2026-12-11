import { APPROVE_DRAFTS } from '@shared/lib/permissions'
import { useState } from 'react'
import { decideRows, unread } from '../../api/approvals'
import type { Morning } from '../../api/morning'
import { FreshnessLine } from '../../components/FreshnessLine'
import { Paged } from '../../components/Paged'
import { Part } from '../../components/Part'
import { useRoleLine } from '../../components/useRoleLine'
import { hrefOf } from '../../lib/hash'
import { ChangeWho } from '../who/ChangeWho'
import { DraftCard } from './DraftCard'
import { ExplanationCard } from './ExplanationCard'
import { UnreadPart } from './UnreadPart'

/** The most cards a list of cards shows at once: a column holds at most six. */
const MOST_CARDS = 6

/**
 * What waits for a person: the drafts to decide and the explanations to confirm, each in full. The role that may decide is said once, above them.
 * What was already decided is the audit trail, under Record. A day with nothing to decide says why, in the server's own words for the agents.
 */
export function ApprovalsBody({ answer }: { answer: Morning }) {
  const rows = decideRows(answer)
  const [edited, setEdited] = useState<string | null>(null)
  const role = useRoleLine(APPROVE_DRAFTS, 'approves or rejects drafts')
  const nothingWaits = rows !== null && rows.waiting.drafts.length === 0 && rows.waiting.explanations.length === 0 && unread(answer).length === 0
  return (
    <>
      <FreshnessLine />
      <p className="dx-note">Nothing is sent. A decision here is recorded under your name, on the exact text you read.</p>
      {!role.allowed && <div className="dx-role-line"><p className="dx-note">{role.line}</p><ChangeWho /></div>}
      {edited !== null && (
        <p role="status" className="dx-note">
          Approved with your changes: the draft to {edited}. Record shows your version and the agent&apos;s original.
        </p>
      )}
      <UnreadPart answer={answer} />
      {rows !== null && rows.waiting.drafts.length > 0 && (
        <Part title="Drafts to decide">
          <Paged rows={rows.waiting.drafts} size={MOST_CARDS}>
            {(page) => (
              <div className="dx-cards">{page.map((draft) => <DraftCard key={draft.name} draft={draft} onApproved={setEdited} />)}</div>
            )}
          </Paged>
        </Part>
      )}
      {rows !== null && rows.waiting.explanations.length > 0 && (
        <Part title="Explanations to confirm">
          <Paged rows={rows.waiting.explanations} size={MOST_CARDS}>
            {(page) => <div className="dx-cards">{page.map((item) => <ExplanationCard key={item.item_id} item={item} />)}</div>}
          </Paged>
        </Part>
      )}
      {nothingWaits && <Part title="Nothing to decide"><p>{answer.agent.reason}</p></Part>}
      <p className="dx-actions"><a href={hrefOf('record')}>What was already decided is under Record</a></p>
    </>
  )
}
