import { Button } from '@shared/ui/ui'
import { useEffect, useId, type RefObject } from 'react'
import { useWho } from '../who/useWho'

interface LinePromptProps {
  /** A line is running: the input is off until it is done. */
  running: boolean
  /** What is on the input line. The Terminal holds it, so that a line chosen from the allowed ones can be put there. */
  typed: string
  onTyped: (line: string) => void
  /** The input itself, so that the Terminal can bring the keyboard to it. */
  input: RefObject<HTMLInputElement | null>
  onRun: (line: string) => void
}

/**
 * The live prompt: one input line, under the Terminal's last line. It waits while a line runs, and the keyboard comes back to it when the line is done.
 * Every line runs under a saved name, so while nobody has said who they are, the input is off and says why, with the button that opens the form.
 */
export function LinePrompt({ running, typed, onTyped, input, onRun }: LinePromptProps) {
  const { name, sayWho } = useWho()
  const why = useId()
  const nobody = name.trim() === ''
  const off = running || nobody
  useEffect(() => { if (!off) input.current?.focus() }, [off, input])
  const submit = () => {
    const line = typed.trim()
    if (line === '' || off) return
    onTyped('')
    onRun(line)
  }
  return (
    <form className="dx-tm-prompt" onSubmit={(event) => { event.preventDefault(); submit() }}>
      <span aria-hidden="true">$</span>
      <input
        ref={input}
        className="dx-tm-input"
        aria-label="Type one line"
        autoComplete="off"
        spellCheck={false}
        value={typed}
        disabled={off}
        aria-describedby={nobody ? why : undefined}
        onChange={(event) => onTyped(event.target.value)}
      />
      {nobody && <span id={why}>Say who you are first: every line runs under a saved name.</span>}
      {nobody && <Button small className="dx-tm-btn" onClick={sayWho}>Say who you are</Button>}
    </form>
  )
}
