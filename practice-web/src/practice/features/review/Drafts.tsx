import { useState } from 'react'
import { api } from '../../../shared/api'
import type { Draft, ExplainedItem, Judge } from '../../../shared/api/types'
import { DraftText } from '../../../shared/components/DraftText'
import { Icon } from '../../../shared/ui/Icon'
import { Button, Empty, Notice } from '../../../shared/ui/ui'
import { APPROVE_DRAFTS } from '../../../shared/lib/permissions'
import { joinNatural, shortSha } from '../../../shared/lib/format'
import { labelsThatMay, mayDo, roleLabel, useDesk } from '../../state/desk'
import { DecideDialog } from './DecideDialog'
import { DecidedBy } from './DecidedBy'
import { ExplainedSection } from './Explained'
import { JudgeNote } from '../../../shared/components/JudgeNote'
import { isWaiting } from './waiting'

type Mode = 'approved' | 'rejected'

/** The file and the fingerprint of the exact text a decision covers: for a developer, one click away from the card. */
function Fingerprint({ draft }: { draft: Draft }) {
  return <p className="small dim">File <span className="mono">{draft.name}</span> · fingerprint <span className="mono" title={draft.sha256}>{shortSha(draft.sha256)}</span></p>
}

/** Where a person reads the draft and decides. Nothing is sent. */
function DraftDialog({ scenario, draft, mode, onClose }: { scenario: string; draft: Draft | null; mode: Mode; onClose: () => void }) {
  const approve = mode === 'approved'
  return (
    <DecideDialog
      scenario={scenario}
      target={draft}
      title={draft ? `${approve ? 'Approve' : 'Reject'} the draft to ${draft.owner}` : 'Decide'}
      action={approve ? 'Approve this text' : 'Reject this text'}
      tone={approve ? 'primary' : 'danger'}
      icon={approve ? 'check' : 'x'}
      ask={{
        label: approve ? 'Note (optional)' : 'Why are you rejecting it?',
        placeholder: approve ? 'For example: checked against the file, fine to go' : 'What needs to change before this can go',
        required: approve ? undefined : 'Say why you are rejecting it.',
      }}
      send={async (by, note) => {
        if (draft) await api.decide(scenario, { draft: draft.name, by, decision: mode, note, sha256: draft.sha256 || undefined })
      }}
      onClose={onClose}
    >
      {draft && (
        <>
          <Notice tone="warn" icon="lock">
            Your name and the exact text below go on record with this decision. If the text changes later, the draft goes back to waiting for a person.
          </Notice>
          <p className="small">To <b>{draft.owner}</b></p>
          <DraftText text={draft.text} label={`The exact text of the draft to ${draft.owner}`} />
          <Fingerprint draft={draft} />
        </>
      )}
    </DecideDialog>
  )
}

/** One sentence on an approval made while findings were out of date: how many items, which, and what had moved. Nothing for any other decision. */
function approvedWhileBehind(d: NonNullable<Draft['decision']>): string {
  const behind = d.decision === 'approved' ? d.out_of_date : undefined
  if (!behind) return ''
  const count = behind.items.length
  const what = count ? `${count} ${count === 1 ? 'item was' : 'items were'} out of date` : 'findings were out of date'
  return `Approved while ${what}${count ? `: ${joinNatural(behind.items)}` : ''}${behind.settings.length ? ` (${behind.settings.join('; ')})` : ''}.`
}

function DraftCard({ draft, judge, onDecide }: { draft: Draft; judge: Judge | null; onDecide: (draft: Draft, mode: Mode) => void }) {
  const [open, setOpen] = useState(false)
  const [why, setWhy] = useState(false)
  const d = draft.decision
  const waiting = isWaiting(draft)
  const blocked = draft.blocked.length > 0
  // Only a role that may approve drafts decides them. The server refuses anyone else too, in plain words, and the log records it.
  const may = useDesk((s) => mayDo(s, APPROVE_DRAFTS))
  const role = useDesk((s) => roleLabel(s))
  const allowed = useDesk((s) => labelsThatMay(s.desk, APPROVE_DRAFTS)[0] ?? 'another role')
  const me = useDesk((s) => s.me?.name ?? '')
  const notYours = `Only ${allowed} may approve or reject a draft, and ${me} is saved as ${role}.`
  return (
    <article className="draft" data-waiting={waiting || undefined}>
      <div className="draft-h">
        <div className="grow">
          <div className="row"><Icon name="file" /><b>To {draft.owner}</b></div>
        </div>
        {waiting
          ? <span className="decision" data-d="waiting"><Icon name="clock" />Waiting for a person</span>
          : d && <span className="decision" data-d={d.decision}><Icon name={d.decision === 'approved' ? 'check-circle' : 'x-circle'} />{d.decision === 'approved' ? 'Approved' : 'Rejected'}</span>}
      </div>
      {d && (
        <p className="small muted">
          {d.decision === 'approved' ? 'Approved' : 'Rejected'} by <DecidedBy by={d.by} role={d.role} storyAt={d.story_at} />.{d.note ? ` Note: ${d.note}` : ''}
          {approvedWhileBehind(d) && ` ${approvedWhileBehind(d)}`}
        </p>
      )}
      {d?.standing === 'changed' && <Notice tone="warn"><b>This decision no longer covers the text.</b> The draft changed after {d.by} decided. Read the new text and decide again.</Notice>}
      {d?.standing === 'gone' && <Notice tone="warn">The draft this decision was about is no longer on disk.</Notice>}
      <Button small variant="ghost" icon={open ? 'chevron-down' : 'chevron-right'} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Hide the text' : 'Read the text'}</Button>
      {open && (
        <>
          <DraftText text={draft.text} label={`Text of the draft to ${draft.owner}`} />
          <Fingerprint draft={draft} />
        </>
      )}
      <JudgeNote marks={draft.marks} judge={judge} draft={draft} />
      <div className="row">
        <Button variant={waiting ? 'primary' : 'default'} small icon="check" unavailable={blocked || may === false} why={may === false ? notYours : 'It cannot be approved yet. The reasons are listed below.'} onClick={() => onDecide(draft, 'approved')}>{waiting ? 'Approve' : d?.decision === 'rejected' ? 'Approve instead' : 'Approve again'}</Button>
        <Button variant="danger" small icon="x" unavailable={may === false} why={notYours} onClick={() => onDecide(draft, 'rejected')}>{waiting ? 'Reject' : d?.decision === 'rejected' ? 'Reject again' : 'Reject instead'}</Button>
      </div>
      {may === false && <Notice tone="warn" icon="lock">{notYours}</Notice>}
      {draft.out_of_date_note && <Notice icon="refresh">{draft.out_of_date_note}</Notice>}
      {blocked && (
        <Notice tone="warn" icon="lock">
          <b>Not ready to approve:</b>
          <ul className="plain-list">{draft.blocked.map((reason, i) => <li key={i}>{reason}</li>)}</ul>
          {draft.out_of_date_detail.length > 0 && (
            <>
              <Button small variant="ghost" icon={why ? 'chevron-down' : 'chevron-right'} aria-expanded={why} onClick={() => setWhy(!why)}>Why</Button>
              {why && <ul className="plain-list">{draft.out_of_date_detail.map((line, i) => <li key={i}>{line}</li>)}</ul>}
            </>
          )}
        </Notice>
      )}
    </article>
  )
}

/** What a person decides on the daily view: the explanations the agent gave, then the drafts of a run, the ones waiting first. The AI judge's notes are advice. */
export function Drafts({ drafts, explained, scenario, judge = null }: { drafts: Draft[]; explained: ExplainedItem[]; scenario: string; judge?: Judge | null }) {
  const [target, setTarget] = useState<{ draft: Draft; mode: Mode } | null>(null)
  const ordered = [...drafts].sort((a, b) => Number(isWaiting(b)) - Number(isWaiting(a)))
  return (
    <div className="stack">
      <ExplainedSection items={explained} scenario={scenario} />
      {explained.length > 0 && drafts.length > 0 && <h4>Drafts</h4>}
      {!drafts.length && <Empty icon="file" title="No drafts yet">Claude's lead agent writes one draft for each owner once the quote check passes. They show up here for a person to decide.</Empty>}
      {ordered.map((d) => <DraftCard key={d.name} draft={d} judge={judge} onDecide={(draft, mode) => setTarget({ draft, mode })} />)}
      <DraftDialog scenario={scenario} draft={target?.draft ?? null} mode={target?.mode ?? 'approved'} onClose={() => setTarget(null)} />
    </div>
  )
}
