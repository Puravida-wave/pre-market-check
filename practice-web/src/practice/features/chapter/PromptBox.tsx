import { useContext, useState } from 'react'
import { PROMPT_USE_LABEL, type Prompt } from '../../chapters/content'
import { useStore } from '../../../shared/hooks/store'
import { PanelContext } from '../terminal/PanelContext'
import { terminal } from '../terminal/session'

/** Said under every prompt: what to do with it, and where. */
const HINT = 'Copy it, then paste it into the terminal below.'

/** A prompt to paste into Claude Code: what it is for, the words in a box, and a pill that copies them. */
export function PromptBox({ prompt }: { prompt: Prompt }) {
  const [copied, setCopied] = useState(false)
  const panel = useContext(PanelContext)
  const mode = useStore(terminal.mode, (s) => s)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(prompt.text)
      if (!panel.open) panel.show()
      setCopied(true)
      setTimeout(() => setCopied(false), 5000)
    } catch {
      setCopied(false)
    }
  }
  return (
    <div className="prompt-box">
      <p className="prompt-use">{PROMPT_USE_LABEL[prompt.use]}</p>
      <div className="prompt-row">
        <p className="prompt-text">{prompt.text}</p>
        <button type="button" className="copy-pill" aria-label={`Copy prompt: ${PROMPT_USE_LABEL[prompt.use]}`} onClick={() => void copy()}>{copied ? 'Copied' : 'Copy prompt'}</button>
      </div>
      <p className="prompt-hint" role="status" data-copied={copied || undefined}>
        {copied ? (mode === 'claude' ? 'Copied. Paste it into the terminal below.' : 'Copied. The terminal is a plain shell: switch it to Claude Code, then paste it there.') : HINT}
      </p>
    </div>
  )
}
