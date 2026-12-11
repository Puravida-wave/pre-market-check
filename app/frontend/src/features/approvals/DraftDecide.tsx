import { shortSha } from '@shared/lib/format'
import { APPROVE_DRAFTS } from '@shared/lib/permissions'
import { Button } from '@shared/ui/ui'
import { useOpenDay } from '../../api/meta'
import type { DecideDraft } from '../../api/morning'
import { useServerLost } from '../../api/serverLost'
import { DecisionDialog } from '../../components/DecisionDialog'
import { DecisionForm } from '../../components/DecisionForm'
import { LateRefusal } from '../../components/LateRefusal'
import { useMay } from '../../components/useMay'
import { LOST_SERVER } from '../../lib/decisionWords'
import { useDecision, type Pin } from '../../lib/useDecision'
import { APPROVE_ASK, REJECT_ASK } from './asks'

/** What was opened: the decision, and the fingerprint (`pin`) of the text the person was shown. The decision is sent on that fingerprint and no other. */
interface Opening extends Pin {
  decision: 'approved' | 'rejected'
  /** The person's own version, only for an approval of a text they changed. A rejection never carries one. */
  text: string | undefined
}

interface DraftDecideProps {
  draft: DecideDraft
  /** The text in the box while a person edits, or null while they do not. */
  edit: string | null
  /** The fingerprint the decision is made on: of the text the edit began on while a person edits, else of the text on the card. */
  pin: string
  /** Said when the server kept an approval with the person's changes. */
  onApproved: (owner: string) => void
}

const BLOCKED = 'It cannot be approved yet. The reasons are listed above.'

/**
 * The second step of a decision on a draft: approve or reject under your own name, on the text you just read. Approve is off while the gate is
 * closed, and reject never is. Only a role that may decide drafts has live buttons. The fingerprint is held when the dialog opens: when the text
 * changes under it, or the server says so, the confirm is off.
 */
export function DraftDecide({ draft, edit, pin, onApproved }: DraftDecideProps) {
  const day = useOpenDay()
  const lost = useServerLost()
  const may = useMay(APPROVE_DRAFTS, 'approve or reject a draft')
  const decision = useDecision<Opening>({
    current: () => draft.sha256,
    changedCode: 'draft_changed',
    record: async (api, opening, by, note) => {
      const body = { day, draft: draft.name, decision: opening.decision, by, sha256: opening.pin, ...(note === '' ? {} : { note }) }
      const taken = await api.post('/api/drafts/decision', { body: opening.text === undefined ? body : { ...body, text: opening.text } })
      if (taken.record.edited) onApproved(draft.owner)
    },
  })
  // A browser's text box gives its lines as LF: a CRLF draft that came back with only its line endings changed is the draft as it is.
  const changed = edit !== null && edit !== draft.text && edit !== draft.text.replaceAll('\r\n', '\n')
  const open = (chosen: Opening['decision']) => (
    decision.open({ decision: chosen, pin, text: chosen === 'approved' && changed ? edit : undefined })
  )
  return (
    <div role="group" aria-label={`Decide the draft to ${draft.owner}`}>
      <div className="row">
        <Button
          variant="primary"
          small
          icon="check"
          unavailable={draft.blocked.length > 0 || !may.allowed || lost}
          why={!may.allowed ? may.why : lost ? LOST_SERVER : BLOCKED}
          onClick={() => open('approved')}
        >Approve</Button>
        <Button
          variant="danger"
          small
          icon="x"
          unavailable={!may.allowed || lost}
          why={!may.allowed ? may.why : LOST_SERVER}
          onClick={() => open('rejected')}
        >
          Reject with a reason
        </Button>
      </div>
      <LateRefusal decision={decision} />
      <DecisionDialog
        target={decision.target}
        title={(opened) => `${opened.decision === 'rejected' ? 'Reject' : 'Approve'} the draft to ${draft.owner}`}
        onClose={decision.close}
      >
        {(opened) => (
          <DecisionForm
            action={opened.decision === 'rejected' ? 'Reject this text' : 'Approve this text'}
            tone={opened.decision === 'rejected' ? 'danger' : 'primary'}
            icon={opened.decision === 'rejected' ? 'x' : 'check'}
            ask={opened.decision === 'rejected' ? REJECT_ASK : APPROVE_ASK}
            decision={decision}
          >
            <p>
              The decision covers the exact text of the draft to <b>{draft.owner}</b>, fingerprint <span className="mono">{shortSha(opened.pin)}</span>.
              {' '}If the text changes later, the draft goes back to waiting for a person.
            </p>
            {opened.text !== undefined && (
              <p>You changed the text. Your version is kept as yours, and the agent&apos;s original stays beside it. Nothing is sent.</p>
            )}
          </DecisionForm>
        )}
      </DecisionDialog>
    </div>
  )
}
