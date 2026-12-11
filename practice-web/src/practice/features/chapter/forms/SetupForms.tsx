import { useState } from 'react'
import type { Ready } from '../../../../shared/api/types'
import { Button } from '../../../../shared/ui/ui'
import { useStore } from '../../../../shared/hooks/store'
import { claude, terminal } from '../../terminal/session'
import { headerStatus } from '../../terminal/status'

/** How Claude Code is doing in the panel below, said again here while a person signs in to it. */
export function ClaudeLiveStatus() {
  const phase = useStore(terminal.state, (s) => s.phase)
  const mode = useStore(terminal.mode, (s) => s)
  const status = useStore(claude.status, (s) => s)
  const shown = mode === 'claude' ? headerStatus(phase, mode, status) : { text: 'The panel below runs your own shell: switch it to Claude Code to sign in there.', tone: 'wait' as const }
  return (
    <p className="live-status" role="status" data-tone={shown?.tone}>
      <i aria-hidden="true" />
      <span>{shown ? shown.text : 'Claude Code cannot run in this panel on this machine. Type claude in your own terminal, in the premarket-agent folder.'}</span>
    </p>
  )
}

/** The one line to paste in the chat, and a button that copies it. */
export function ReadySummary({ ready }: { ready: Ready | null }) {
  const [copied, setCopied] = useState(false)
  if (!ready?.summary) return <p className="hint">Press Check in the third task, and the line to paste in the chat appears here.</p>
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(ready.summary)
      setCopied(true)
      setTimeout(() => setCopied(false), 4000)
    } catch {
      setCopied(false)
    }
  }
  return (
    <div className="ready-summary">
      <p className="ready-line mono">{ready.summary}</p>
      <div className="ready-copy">
        <Button small onClick={() => void copy()}>{copied ? 'Copied' : 'Copy'}</Button>
        <span className="hint" role="status">Paste this in the chat.</span>
      </div>
    </div>
  )
}
