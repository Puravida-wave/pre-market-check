import { FitAddon } from '@xterm/addon-fit'
import { Terminal as Xterm } from '@xterm/xterm'
import '@xterm/xterm/css/xterm.css'
import { useEffect, useRef } from 'react'
import { Icon } from '../../../shared/ui/Icon'
import { Button } from '../../../shared/ui/ui'
import { useStore } from '../../../shared/hooks/store'
import { terminalLook } from './look'
import { terminal, UNAVAILABLE_TEXT, type TerminalMode, type TerminalState } from './session'

function message(state: TerminalState, mode: TerminalMode): string | null {
  const name = mode === 'claude' ? 'Claude Code' : 'The terminal'
  switch (state.phase) {
    case 'starting': return mode === 'claude' ? 'Starting Claude Code' : 'Starting the terminal'
    case 'unavailable': return UNAVAILABLE_TEXT
    case 'error': return `${name} did not start. ${state.message ?? ''}`
    case 'exited': return `${name} has stopped${state.exitCode === null ? '' : ` (exit code ${state.exitCode})`}.`
    case 'running': return null
  }
}

/** What is on the screen now, line by line, where the shell or Claude Code draws. Scrolled-off lines are not part of it. */
function visibleText(xterm: Xterm): string {
  const buffer = xterm.buffer.active
  return Array.from({ length: xterm.rows }, (_, row) => buffer.getLine(buffer.baseY + row)?.translateToString(true) ?? '').join('\n')
}

/**
 * The shell of the app, in the repo folder. It stays mounted while its panel is hidden, so nothing it printed is lost. `quiet` is for a page where
 * it shows from the start: arriving there leaves the keyboard where it was.
 */
export function Terminal({ active, quiet }: { active: boolean; quiet?: boolean }) {
  const box = useRef<HTMLDivElement>(null)
  const screen = useRef<Xterm | null>(null)
  const state = useStore(terminal.state, (s) => s)
  const mode = useStore(terminal.mode, (s) => s)

  useEffect(() => {
    const el = box.current!
    const xterm = new Xterm({ ...terminalLook(), cursorBlink: true, scrollback: 5000 })
    const fitter = new FitAddon()
    xterm.loadAddon(fitter)
    xterm.open(el)
    screen.current = xterm
    // A hidden box has no size, so there is nothing to fit until the panel is shown.
    const refit = () => {
      if (el.clientWidth > 0 && el.clientHeight > 0) fitter.fit()
    }
    refit()
    const observer = new ResizeObserver(refit)
    observer.observe(el)
    const retheme = new MutationObserver(() => {
      xterm.options.theme = terminalLook().theme
    })
    retheme.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    const typed = xterm.onData((data) => terminal.send(data))
    const resized = xterm.onResize(({ cols, rows }) => terminal.resize(cols, rows))
    terminal.attach({ write: (data) => xterm.write(data), reset: () => xterm.reset(), text: () => visibleText(xterm), focus: () => xterm.focus() }, xterm.cols, xterm.rows)
    return () => {
      observer.disconnect()
      retheme.disconnect()
      typed.dispose()
      resized.dispose()
      terminal.detach()
      xterm.dispose()
    }
  }, [])

  // Showing the panel again, the person can type at once.
  useEffect(() => {
    if (active && !quiet) requestAnimationFrame(() => screen.current?.focus())
  }, [active, quiet])

  const text = message(state, mode)
  return (
    <div className="term">
      <div className="term-screen">
        <div className="term-box" ref={box} role="group" aria-label="Terminal" />
        {text && (
          <div className="term-msg" role="status">
            <Icon name={state.phase === 'unavailable' ? 'info' : 'code'} size={22} />
            <p>{text}</p>
            {(state.phase === 'exited' || state.phase === 'error') && <Button small onClick={() => void terminal.restart()}>{mode === 'claude' ? 'Start Claude Code again' : 'Start a new terminal'}</Button>}
          </div>
        )}
      </div>
    </div>
  )
}
