import { Button } from '@shared/ui/ui'
import { useEffect, useId, useRef } from 'react'
import type { Limit } from './types'

interface FillProps {
  limit: Limit
  value: string
  why: string
  problem: string | null
  onValue: (value: string) => void
  onWhy: (why: string) => void
  onClose: () => void
}

/**
 * The first step of changing a limit: the new value, and a reason if there is one. The keyboard is in the value whenever this step is shown. The
 * server's refusal, if there was one, stands beside the field.
 */
export function LimitFill({ limit, value, why, problem, onValue, onWhy, onClose }: FillProps) {
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => input.current?.focus(), [])
  const errorId = useId()
  const fieldId = useId()
  const whyId = useId()
  return (
    <>
      <div className="field">
        <label htmlFor={fieldId}>New value</label>
        <input
          ref={input}
          id={fieldId}
          className="input"
          inputMode="decimal"
          autoComplete="off"
          value={value}
          aria-invalid={problem !== null}
          aria-describedby={problem === null ? undefined : errorId}
          onChange={(event) => onValue(event.target.value)}
        />
        {limit.unit && <span className="dim"> {limit.unit}</span>}
        {problem !== null && <p id={errorId} className="error-text" role="alert">{problem}</p>}
      </div>
      <div className="field">
        <label htmlFor={whyId}>Why (optional)</label>
        <input id={whyId} className="input" autoComplete="off" value={why} onChange={(event) => onWhy(event.target.value)} />
      </div>
      <p className="dx-actions">
        <Button variant="primary" type="submit">Review the change</Button>
        <Button variant="ghost" onClick={onClose}>Cancel</Button>
      </p>
    </>
  )
}
