import { Button } from '@shared/ui/ui'
import { useEffect, useRef } from 'react'
import { valueWords } from './limitWords'
import type { Limit } from './types'

interface CheckProps {
  limit: Limit
  typed: string
  why: string
  by: string
  busy: boolean
  onBack: () => void
  onClose: () => void
}

/**
 * The second step: the old and the new value side by side, and the name it will be recorded under. The keyboard is put on the check, because the
 * field it was in is gone. Nothing is set until the button is pressed.
 */
export function LimitCheck({ limit, typed, why, by, busy, onBack, onClose }: CheckProps) {
  const check = useRef<HTMLFieldSetElement>(null)
  useEffect(() => check.current?.focus(), [])
  return (
    <>
      <fieldset ref={check} tabIndex={-1} className="dx-check-step">
        <legend>Check before it is set</legend>
        <p>Now: {limit.value === null ? 'not set yet' : valueWords(limit)}</p>
        <p>New: {typed}{limit.unit ? ` ${limit.unit}` : ''}</p>
        {why && <p>Why: {why}</p>}
        <p>It will be recorded under {by}.</p>
      </fieldset>
      <p className="dx-actions">
        <Button variant="primary" type="submit" busy={busy}>Set it under my name</Button>
        <Button onClick={onBack}>Back</Button>
        <Button variant="ghost" onClick={onClose}>Cancel</Button>
      </p>
    </>
  )
}
