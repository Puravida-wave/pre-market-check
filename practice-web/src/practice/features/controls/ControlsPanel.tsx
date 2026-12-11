import type { ReactNode } from 'react'
import { api } from '../../../shared/api'
import type { Controls } from '../../../shared/api/types'
import { Dialog, ErrorState, Skeleton } from '../../../shared/ui/ui'
import { useAsync } from '../../../shared/hooks/useAsync'

const NONE = 'Not set yet.'

function Section({ chapter, title, children }: { chapter: number; title: string; children: ReactNode }) {
  return (
    <section className="control" aria-label={title}>
      <h3 className="control-h"><span className="control-n" aria-hidden="true">{chapter}</span>{title}</h3>
      {children}
    </section>
  )
}

const Empty = () => <p className="control-none">{NONE}</p>

/** What the person has set so far, one section for each chapter that sets something. Each fills in as its chapter runs. */
function Body({ controls }: { controls: Controls }) {
  const { borrow_limit: limit, answer_key: key, job_card: card } = controls
  return (
    <div className="controls">
      <Section chapter={1} title="Alert levels that block">
        {controls.alert_levels.length ? <ul className="control-tags">{controls.alert_levels.map((l) => <li key={l}>{l}</li>)}</ul> : <Empty />}
      </Section>
      <Section chapter={3} title="Borrow limit">
        {limit ? <p>{limit.value.toFixed(2)}, set by {limit.set_by} at {limit.set_at}.</p> : <Empty />}
      </Section>
      <Section chapter={5} title="Locked actions">
        {controls.locked_actions.length ? (
          <ul className="control-list">
            {controls.locked_actions.map((a) => <li key={a.action}><b>{a.action}</b><span>Hook: {a.hook || 'none'}</span><span>Deny rule: {a.deny || 'none'}</span></li>)}
          </ul>
        ) : <Empty />}
      </Section>
      <Section chapter={6} title="Owners table">
        {controls.owners.length ? <dl className="control-pairs">{controls.owners.map((o) => <div key={o.route}><dt>{o.route.replace(/_/g, ' ')}</dt><dd>{o.owner}</dd></div>)}</dl> : <Empty />}
      </Section>
      <Section chapter={7} title="Answer key">
        {key.written ? <p>Written{key.by ? ` by ${key.by}` : ''}. The agents cannot read it.</p> : <Empty />}
      </Section>
      <Section chapter={8} title="Job card">
        {card.ready_by || card.owner || card.deputy ? (
          <dl className="control-pairs">
            <div><dt>Ready by</dt><dd>{card.ready_by || 'not set'}</dd></div>
            <div><dt>Owner</dt><dd>{card.owner || 'not set'}</dd></div>
            <div><dt>Deputy</dt><dd>{card.deputy || 'not set'}</dd></div>
          </dl>
        ) : <Empty />}
      </Section>
    </div>
  )
}

function Panel() {
  const controls = useAsync(() => api.controls(), [])
  if (controls.status === 'error' && !controls.data) return <ErrorState title="Your controls did not load" message={controls.error ?? ''} onRetry={controls.reload} />
  if (!controls.data) return <Skeleton lines={8} height={16} />
  return <Body controls={controls.data} />
}

/** Your controls: the limits and rules you have set, in one place. No passwords and nothing live. */
export function ControlsPanel({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Dialog open={open} onClose={onClose} title="Your controls" side>
      {open && <><p className="tab-note">What you have set so far. Each section fills in as its chapter runs.</p><Panel /></>}
    </Dialog>
  )
}
