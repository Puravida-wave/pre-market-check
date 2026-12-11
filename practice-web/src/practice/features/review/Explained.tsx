import { useState } from 'react'
import { api } from '../../../shared/api'
import type { ExplainedCitation, ExplainedItem } from '../../../shared/api/types'
import { Icon } from '../../../shared/ui/Icon'
import { StatePill } from '../../../shared/components/Pills'
import { Button, Notice } from '../../../shared/ui/ui'
import { displayPath } from '../../../shared/lib/paths'
import { DecideDialog } from './DecideDialog'
import { DecidedBy } from './DecidedBy'
import { isPending } from './waiting'

/** The thing an item is about, without the number of its check: "UBS", not "3:UBS". The full id stays in the tooltip. */
const plainItem = (id: string): string => id.replace(/^[^:]+:/, '')

type Answer = 'confirmed' | 'refused'

/** What a source says: the value it holds, and the words quoted from it. */
const said = (c: ExplainedCitation): string => [c.field && c.value ? `${c.field}: ${c.value}` : c.value, c.quote ? `"${c.quote}"` : ''].filter(Boolean).join(' ')

function ExplainedCard({ item, onDecide }: { item: ExplainedItem; onDecide: (item: ExplainedItem, answer: Answer) => void }) {
  const c = item.confirmation
  const pending = isPending(item)
  return (
    <article className="draft" data-waiting={pending || undefined}>
      <div className="draft-h">
        <div className="grow">
          <div className="row"><b title={item.item_id}>{plainItem(item.item_id)}</b><span className="small muted">Code said</span><StatePill state={item.engine_state} /></div>
          {item.finding_id && <div className="small muted">Finding {item.finding_id}</div>}
        </div>
        {pending
          ? <span className="decision" data-d="waiting"><Icon name="clock" />Waiting for a person</span>
          : c && <span className="decision" data-d={c.decision === 'confirmed' ? 'approved' : 'rejected'}><Icon name={c.decision === 'confirmed' ? 'check-circle' : 'x-circle'} />{c.decision === 'confirmed' ? 'Confirmed' : 'Refused'}</span>}
      </div>
      <div>
        <p className="mini-h">The lead agent says</p>
        <p>{item.explanation}</p>
      </div>
      <div>
        <p className="mini-h">Its sources</p>
        {item.citations.length
          ? <ul className="plain-list">{item.citations.map((s, i) => <li key={i}><span className="mono">{displayPath(s.file)}:{s.line}</span>{said(s) && ` ${said(s)}`}</li>)}</ul>
          : <p className="small muted">The lead agent gave no sources.</p>}
      </div>
      {c?.current && (
        <p className="small muted">
          {c.decision === 'confirmed'
            ? <>Confirmed by <DecidedBy by={c.by} role={c.role} storyAt={c.story_at} />.{c.note ? ` Note: ${c.note}` : ''}</>
            : <>Refused by <DecidedBy by={c.by} role={c.role} storyAt={c.story_at} />{c.note ? `: ${c.note}` : '.'}</>}
        </p>
      )}
      {c && !c.current && <Notice tone="warn"><b>The explanation changed after this decision.</b> Decide again.</Notice>}
      <div className="row">
        <Button variant={pending ? 'primary' : 'default'} small icon="check" aria-label={`Confirm ${item.item_id}`} onClick={() => onDecide(item, 'confirmed')}>Confirm</Button>
        <Button variant="danger" small icon="x" aria-label={`Refuse ${item.item_id}`} onClick={() => onDecide(item, 'refused')}>Refuse</Button>
      </div>
    </article>
  )
}

/** Engine problems the agent called a known explanation. A person checks each reason, then confirms or refuses it. */
export function ExplainedSection({ items, scenario }: { items: ExplainedItem[]; scenario: string }) {
  const [target, setTarget] = useState<{ item: ExplainedItem; answer: Answer } | null>(null)
  if (!items.length) return null
  const item = target?.item ?? null
  const confirm = target?.answer !== 'refused'
  return (
    <section className="stack" aria-labelledby="explained-h">
      <h4 id="explained-h">Problems the lead agent explained away</h4>
      <p className="tab-note">Code flagged these. The lead agent says there is a known reason. Check each reason and its sources, then confirm it or refuse it. No draft can be approved until each one is confirmed.</p>
      {items.map((it) => <ExplainedCard key={it.item_id} item={it} onDecide={(i, answer) => setTarget({ item: i, answer })} />)}
      <DecideDialog
        scenario={scenario}
        target={item}
        title={item ? `${confirm ? 'Confirm' : 'Refuse'} ${item.item_id}` : 'Decide'}
        action={confirm ? 'Confirm this reason' : 'Refuse this reason'}
        tone={confirm ? 'primary' : 'danger'}
        icon={confirm ? 'check' : 'x'}
        ask={{
          label: confirm ? 'Note (optional)' : 'Why are you refusing it?',
          placeholder: confirm ? 'For example: checked the source, the reason holds' : 'What is wrong with the reason',
          required: confirm ? undefined : 'Say why you are refusing it.',
        }}
        send={async (by, note) => {
          if (target) await api.confirmExplanation(scenario, { item_id: target.item.item_id, by, decision: target.answer, note: note || undefined, digest: target.item.digest })
        }}
        onClose={() => setTarget(null)}
      >
        {item && (
          <>
            <Notice tone="warn" icon="lock">Your name goes on record with this decision. If the lead agent changes its reason later, you will be asked to decide again.</Notice>
            <p className="small"><b title={item.item_id}>{plainItem(item.item_id)}</b> · code said <StatePill state={item.engine_state} /></p>
            <div className="exact" tabIndex={0} role="region" aria-label={`The lead agent's reason for ${item.item_id}`}><pre>{item.explanation}</pre></div>
          </>
        )}
      </DecideDialog>
    </section>
  )
}
