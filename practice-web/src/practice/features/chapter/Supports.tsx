import { useEffect, useRef, type ReactNode } from 'react'
import type { Prompt } from '../../chapters/content'
import type { Entry } from '../../../shared/lib/glossary'
import { useStore } from '../../../shared/hooks/store'
import { ClaudePanel } from '../terminal/ClaudePanel'
import { claude, terminal } from '../terminal/session'
import { headerStatus, statusWords } from '../terminal/status'
import { PromptBox } from './PromptBox'

export type SupportId = 'claude' | 'dictionary' | 'sits'

interface Props {
  /** The panel that is open, or none. */
  open: SupportId | null
  onOpen: (open: SupportId | null) => void
  /** The prompts of the task that are not its control. */
  prompts: Prompt[]
  /** The words of this page that the glossary explains. */
  words: Entry[]
  /** The system around this task: where it sits. */
  sits: ReactNode
  /** Claude Code does this task: its terminal is the block and always shows, and the other two are quiet links beside the heading. */
  lead?: boolean
}

function Dictionary({ words }: { words: Entry[] }) {
  if (!words.length) return <p className="hint">No word on this page needs explaining.</p>
  return (
    <dl className="dictionary">
      {words.map((w) => <div key={w.id}><dt>{w.term}</dt><dd>{w.meaning}</dd></div>)}
    </dl>
  )
}

/**
 * Directly under the exercise. On most tasks, three quiet buttons: each opens one panel below the row, one at a time, closed until asked. On a task
 * Claude Code does (`lead`), its terminal is the block and always shows, and the other two are quiet links beside the heading. The terminal panel
 * stays mounted while it is closed, so its session keeps running and nothing it printed is lost; the other two are drawn only while open.
 */
export function Supports({ open, onOpen, prompts, words, sits, lead }: Props) {
  const phase = useStore(terminal.state, (s) => s.phase)
  const mode = useStore(terminal.mode, (s) => s)
  const status = useStore(claude.status, (s) => s)
  const tone = headerStatus(phase, mode, status)?.tone
  const panel = useRef<HTMLDivElement>(null)
  // Opening a panel moves the keyboard into it and brings it into view. Where Claude Code does the task its terminal shows from the start: arriving
  // there moves neither the page nor the keyboard.
  // It answers a panel being opened, and nothing else: going from one exercise to the next opens none.
  useEffect(() => {
    if (!open || (lead && open === 'claude')) return
    panel.current?.focus()
    panel.current?.scrollIntoView?.({ block: 'nearest' })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open])
  const toggle = (id: SupportId) => onOpen(open === id ? null : id)
  const button = (id: SupportId, label: string, note?: string) => (
    <button type="button" className="support-btn" aria-expanded={open === id} aria-controls={`support-${id}`} data-tone={id === 'claude' ? tone : undefined} onClick={() => toggle(id)}>
      {label}
      {note && <span className="support-note"> · {note}</span>}
    </button>
  )
  return (
    <section className="supports" aria-labelledby="supports-label">
      {lead ? (
        <div className="reasoning-head">
          <h2 className="eyebrow" id="supports-label">Claude's reasoning<span className="support-note"> · {statusWords(phase, mode, status)}</span></h2>
          <button type="button" className="quiet-link" aria-expanded={open === 'dictionary'} onClick={() => toggle('dictionary')}>Dictionary</button>
          <button type="button" className="quiet-link" aria-expanded={open === 'sits'} onClick={() => toggle('sits')}>Where this sits</button>
        </div>
      ) : (
        <>
          <h2 className="eyebrow" id="supports-label">Supports</h2>
          <div className="supports-row">
            {button('claude', 'Terminal', statusWords(phase, mode, status))}
            {button('dictionary', 'Dictionary')}
            {button('sits', 'Where this sits')}
          </div>
        </>
      )}
      <div className="support-panel" id="support-claude" ref={open === 'claude' ? panel : undefined} tabIndex={-1} hidden={!lead && open !== 'claude'}>
        {prompts.length > 0 && <div className="support-prompts">{prompts.map((p) => <PromptBox key={p.text} prompt={p} />)}</div>}
        <ClaudePanel active={lead || open === 'claude'} quiet={lead} />
      </div>
      {open === 'dictionary' && <div className="support-panel" id="support-dictionary" ref={panel} tabIndex={-1} aria-label="Dictionary" role="region"><Dictionary words={words} /></div>}
      {open === 'sits' && <div className="support-panel" id="support-sits" ref={panel} tabIndex={-1} aria-label="Where this sits" role="region">{sits}</div>}
    </section>
  )
}
