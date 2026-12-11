import { useStore } from '../../../shared/hooks/store'
import { claude, terminal, type TerminalMode } from './session'
import { headerStatus } from './status'
import { Terminal } from './Terminal'

const LABEL: Record<TerminalMode, string> = { claude: 'Claude Code', shell: 'Terminal' }
const NOTE: Record<TerminalMode, string> = {
  claude: 'Claude Code runs here. Send to Claude puts your prompt on the line below, and you watch what it does.',
  shell: 'Your own shell, in the repo folder. Switch to Claude Code for the prompts.',
}

/**
 * Claude Code, in a dark panel. The server starts Claude Code in the repo folder, so a prompt sent or pasted here goes to it and not to a bare shell;
 * the header says how it is doing and has a Restart. A second mode is the person's own shell. `active` is whether the panel is showing: the terminal
 * stays alive while it is hidden, so nothing it printed is lost. `quiet` is for a page where the panel shows from the start: it does not take the
 * keyboard on arrival. Claude Code is the tool the room builds and tests the system with, never the daily way in.
 */
export function ClaudePanel({ active, quiet }: { active: boolean; quiet?: boolean }) {
  const phase = useStore(terminal.state, (s) => s.phase)
  const mode = useStore(terminal.mode, (s) => s)
  const status = useStore(claude.status, (s) => s)
  const shown = headerStatus(phase, mode, status)
  return (
    <section className="claude" aria-label={LABEL[mode]}>
      <div className="claude-head">
        <i className="claude-dot" data-tone={shown?.tone} aria-hidden="true" />
        <h3>{LABEL[mode]} <span>· in your DevPod</span></h3>
        <div className="claude-modes" role="group" aria-label="What the panel runs">
          {(['claude', 'shell'] as const).map((m) => (
            <button key={m} type="button" aria-pressed={mode === m} onClick={() => void terminal.switchTo(m)}>{LABEL[m]}</button>
          ))}
        </div>
        <span className="claude-status" role="status" data-tone={shown?.tone}>{shown?.text}</span>
        {phase !== 'unavailable' && <button type="button" className="claude-toggle" onClick={() => void terminal.restart()}>{mode === 'claude' ? 'Restart Claude Code' : 'Restart terminal'}</button>}
      </div>
      <p className="claude-note">{NOTE[mode]}</p>
      <div className="claude-body">
        <Terminal active={active} quiet={quiet} />
      </div>
    </section>
  )
}
