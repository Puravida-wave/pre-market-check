import { memo, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { ActivityEvent, ActivityKind } from '../../../../shared/api/types'
import { Icon, type IconName } from '../../../../shared/ui/Icon'
import { Button, ErrorState } from '../../../../shared/ui/ui'
import { actorLabel, dateUtc, firstSentence, formatUtc, isBlocked, isHeld, isStopCheck, timeUtc } from '../../../../shared/lib/format'
import { scrubPaths } from '../../../../shared/lib/paths'
import { loadActivity, useActivity } from '../../../state/live'

const KIND_ICON: Record<ActivityKind, IconName> = {
  command: 'code',
  read: 'file',
  search: 'search',
  write: 'edit',
  delegate: 'git',
  blocked: 'shield-x',
  say: 'spark',
  decision: 'person',
  start: 'play',
  finish: 'check-circle',
}

const KIND_WORD: Record<ActivityKind, string> = {
  command: 'ran',
  read: 'read',
  search: 'searched',
  write: 'wrote',
  delegate: 'handed on',
  blocked: 'blocked',
  say: 'said',
  decision: 'decided',
  start: 'started',
  finish: 'finished',
}

const PAGE = 250
const LONG_TEXT = 170

/**
 * One row. A blocked call shows its reason's first sentence, and the row opens to the rest. The stop check's own line reads as a sentence with the
 * check as its actor ("Stop check held the run: ..."): when it held the run, its text already says why, so the full reason waits behind the button.
 */
const Row = memo(function Row({ e, newDay }: { e: ActivityEvent; newDay: boolean }) {
  const [open, setOpen] = useState(false)
  const blocked = isBlocked(e)
  const held = isHeld(e)
  const text = scrubPaths(e.text)
  // A detail that only says the text again is not shown.
  const detail = e.detail && e.detail !== e.text ? scrubPaths(e.detail) : ''
  const reason = firstSentence(detail)
  // A hold says why in its own text, so its whole reason waits behind the button.
  const reasonFolded = held && detail !== ''
  const longText = text.length > LONG_TEXT || text.includes('\n')
  const more = reasonFolded || reason.more || longText
  return (
    <>
      {newDay && <div className="feed-day" role="separator"><span>{dateUtc(e.ts)}</span></div>}
      <div className="feed-row" data-blocked={blocked || held || undefined} data-source={e.source}>
        <time className="feed-t mono num" dateTime={e.ts} title={formatUtc(e.ts)}>{timeUtc(e.ts)}</time>
        <span className="feed-k" title={KIND_WORD[e.kind]}>
          <Icon name={KIND_ICON[e.kind] ?? 'dot'} />
          <span className="sr-only">{KIND_WORD[e.kind]}</span>
        </span>
        <span className="feed-who" data-source={e.source} title={isStopCheck(e) ? 'The check that holds a run until its findings are finished' : e.source}>{actorLabel(e.actor)}</span>
        <span className="feed-text">
          <span className="feed-line">
            {blocked && <b className="feed-blocked">Blocked</b>}
            <span className={open ? 'feed-body-text' : 'feed-body-text feed-clamp'}>{text}</span>
          </span>
          {detail && (open || !reasonFolded) && <span className="feed-detail">{open ? detail : reason.head}</span>}
          {more && (
            <button type="button" className="feed-expand" aria-expanded={open} onClick={() => setOpen(!open)}>
              {open ? 'Show less' : blocked || held ? 'Show the whole reason' : 'Show more'}
            </button>
          )}
        </span>
      </div>
    </>
  )
})

/** The log of what the agent did, with a switch to show only the blocked calls. */
export function ActivityFeed() {
  const events = useActivity((s) => s.events)
  const status = useActivity((s) => s.status)
  const error = useActivity((s) => s.error)
  const [blockedOnly, setBlockedOnly] = useState(false)
  const [limit, setLimit] = useState(PAGE)
  const box = useRef<HTMLDivElement>(null)
  // Newest at the bottom. Follow it, until the person scrolls up. Then stay where they are.
  const following = useRef(true)

  // What is drawn is what is counted. Every number in the header comes from `shown`.
  const visible = useMemo(() => (blockedOnly ? events.filter(isBlocked) : events), [events, blockedOnly])
  const shown = visible.length > limit ? visible.slice(visible.length - limit) : visible
  const blockedShown = useMemo(() => shown.reduce((n, e) => n + (isBlocked(e) ? 1 : 0), 0), [shown])
  const heldShown = useMemo(() => shown.reduce((n, e) => n + (isHeld(e) ? 1 : 0), 0), [shown])
  const folded = visible.length - shown.length

  useLayoutEffect(() => {
    const el = box.current
    if (el && following.current) el.scrollTop = el.scrollHeight
  }, [shown.length])

  const onScroll = () => {
    const el = box.current
    if (el) following.current = el.scrollHeight - el.scrollTop - el.clientHeight < 28
  }

  return (
    <section className="feed" aria-label="Activity log">
      <div className="feed-bar">
        <span className="feed-status">
          {status === 'ready' ? `${shown.length} ${shown.length === 1 ? 'event' : 'events'}${blockedShown ? ` · ${blockedShown} blocked` : ''}${heldShown ? ` · ${heldShown} held` : ''}${folded > 0 ? ` · ${folded} earlier hidden` : ''}` : status === 'loading' ? 'Loading' : ''}
        </span>
        <Button small aria-pressed={blockedOnly} onClick={() => setBlockedOnly(!blockedOnly)}>Show blocked only</Button>
      </div>

      <div className="feed-body" ref={box} onScroll={onScroll} tabIndex={0} role="log" aria-label="Activity, oldest first, newest at the bottom">
        {status === 'error' && <div className="feed-pad"><ErrorState title="The log did not load" message={error ?? ''} onRetry={() => void loadActivity().catch(() => undefined)} /></div>}
        {status === 'loading' && <div className="feed-pad dim small">Loading the activity</div>}
        {status === 'ready' && visible.length === 0 && (
          <div className="feed-empty">
            <Icon name="shield" size={22} />
            <div>
              <b>{blockedOnly ? 'Nothing was blocked' : 'Nothing yet'}</b>
              <p>{blockedOnly
                ? 'When the guard stops the agent from doing something it should not, the call shows up here with the reason.'
                : 'Every command, file read and search the agents make shows up here, along with every call the guard blocks. Run Claude Code in the panel below to see it.'}</p>
            </div>
          </div>
        )}
        {folded > 0 && <div className="feed-more"><Button small variant="ghost" onClick={() => setLimit(limit + PAGE)}>Show {Math.min(PAGE, folded)} earlier events</Button></div>}
        {shown.map((e, i) => <Row key={e.seq} e={e} newDay={i === 0 || dateUtc(shown[i - 1]!.ts) !== dateUtc(e.ts)} />)}
      </div>
    </section>
  )
}
