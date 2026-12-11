import { StatePill } from '@shared/components/Pills'
import { Button } from '@shared/ui/ui'
import { useOpenDay } from '../../api/meta'
import type { DecideExplanation } from '../../api/morning'
import { useServerLost } from '../../api/serverLost'
import { DecisionDialog } from '../../components/DecisionDialog'
import { DecisionForm } from '../../components/DecisionForm'
import { LateRefusal } from '../../components/LateRefusal'
import { NoteBox } from '../../components/NoteBox'
import { NotRecorded } from '../../components/NotRecorded'
import { LOST_SERVER, SAVED_PERSON_ONLY } from '../../lib/decisionWords'
import { useDecision, type Pin } from '../../lib/useDecision'
import { useWho } from '../who/useWho'
import { APPROVE_ASK, REJECT_ASK } from './asks'
import { DecisionMade } from './DecisionMade'
import '../../components/words.css'

/** What was opened: the answer, and the digest (`pin`) of the explanation the person was shown. The answer is sent on that digest and no other. */
interface Opening extends Pin {
  answer: 'confirmed' | 'refused'
}

/**
 * A problem code found that the agents explained away. A person approves or rejects the explanation before any draft can be approved: the record
 * calls them confirmed and refused. The state is code's, and the explanation is the agents'. Approve is the one main button. The digest is held when
 * the dialog opens, as for a draft. Any saved person may answer it: the desk names no role for this, and the server checks only that the name is saved.
 */
export function ExplanationCard({ item }: { item: DecideExplanation }) {
  const day = useOpenDay()
  const lost = useServerLost()
  const saved = useWho().me !== null
  const decision = useDecision<Opening>({
    current: () => item.digest,
    changedCode: 'explanation_changed',
    record: (api, opening, by, note) => api.post('/api/explanations/decision', {
      body: { day, item_id: item.item_id, decision: opening.answer, by, digest: opening.pin, ...(note === '' ? {} : { note }) },
    }),
  })
  const confirmation = item.confirmation
  const why = saved ? LOST_SERVER : SAVED_PERSON_ONLY
  const open = (answer: Opening['answer']) => decision.open({ answer, pin: item.digest })
  return (
    <article className="dx-draft" aria-label={`Explanation for ${item.item_id}`} data-state={item.state}>
      <p className="dx-card-title">
        {item.item_id} <span className="dx-who" data-who="code">Code said</span>
        {' '}{item.engine_state === null ? <NotRecorded /> : <StatePill state={item.engine_state} />}
      </p>
      <p><span className="dx-who" data-who="agent">The agents&apos; explanation</span> {item.explanation}</p>
      {confirmation !== null && (
        <p className="dx-meta">
          <DecisionMade
            verb={confirmation.decision === 'confirmed' ? 'Confirmed' : 'Refused'}
            by={confirmation.by}
            role={confirmation.role}
            story={confirmation.story_at}
            at={confirmation.at}
            note={confirmation.note}
          />
          {!confirmation.current && ' The explanation changed after this, so it needs a person again.'}
        </p>
      )}
      {item.state === 'waiting' && (
        <div role="group" aria-label={`Answer the explanation for ${item.item_id}`}>
          <div className="row">
            <Button small variant="primary" icon="check" unavailable={!saved || lost} why={why} onClick={() => open('confirmed')}>Approve</Button>
            <Button small variant="danger" icon="x" unavailable={!saved || lost} why={why} onClick={() => open('refused')}>Reject with a reason</Button>
          </div>
        </div>
      )}
      <NoteBox about={{ kind: 'item', id: item.item_id }} />
      <LateRefusal decision={decision} />
      <DecisionDialog
        target={decision.target}
        title={(opened) => `${opened.answer === 'refused' ? 'Reject' : 'Approve'} the explanation for ${item.item_id}`}
        onClose={decision.close}
      >
        {(opened) => (
          <DecisionForm
            action={opened.answer === 'refused' ? 'Reject the explanation' : 'Approve the explanation'}
            tone={opened.answer === 'refused' ? 'danger' : 'primary'}
            icon={opened.answer === 'refused' ? 'x' : 'check'}
            ask={opened.answer === 'refused' ? REJECT_ASK : APPROVE_ASK}
            decision={decision}
          >
            <p>The agents say: {item.explanation}</p>
          </DecisionForm>
        )}
      </DecisionDialog>
    </article>
  )
}
