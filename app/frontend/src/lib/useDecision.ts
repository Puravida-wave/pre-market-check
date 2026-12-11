import { useCallback, useState } from 'react'
import type { Api } from '../api/api'
import { useSending } from '../api/sending'
import { CHANGED_WHILE_OPEN } from './decisionWords'

/** What a person opened a decision on: the fingerprint (`pin`) of what they were shown, the sha256 of a draft or the digest of an explanation or a market. */
export interface Pin {
  pin: string
}

/** What the form of a decision needs of it: to send under a name, to say it is sending, the server's refusal, and whether the confirm is off. */
export interface Deciding {
  sending: boolean
  /** The server's own sentence for the last decision it refused, or null. */
  refusal: string | null
  /** The sentence that says the confirm is off because what was shown has changed, or undefined while it is the same. */
  unavailable: string | undefined
  /** Sends the decision under this name and with this note. Answers whether the server took it. */
  send: (by: string, note: string) => Promise<boolean>
  close: () => void
}

export interface Decision<T extends Pin> extends Deciding {
  /** What was opened, or null while nothing is. It stays what it was, whatever the page reads in the meantime. */
  target: T | null
  open: (target: T) => void
  /** Take away a refusal that arrived after the dialog was closed. */
  dismiss: () => void
}

interface DecisionOptions<T extends Pin> {
  /** The fingerprint of what the opened thing is on screen now, or null when it is no longer there: the confirm is then off. */
  current: (opened: T) => string | null
  /** The code of the 409 with which the server says what was decided on is no longer the current one. */
  changedCode: string
  /** Makes the one call that records the decision. The server refuses it in its own words. */
  record: (api: Api, opening: T, by: string, note: string) => Promise<unknown>
}

/**
 * A decision is made on the exact text a person read. The fingerprint is held when the dialog opens. When the page reads the text again and it is not
 * the same, or the server says so with a 409 of its own code, the confirm is off until the person closes the dialog and reads it again. A refusal that
 * arrives with the dialog already closed is kept, for the card that owns the decision to say where the person is looking.
 */
export function useDecision<T extends Pin>({ current, changedCode, record }: DecisionOptions<T>): Decision<T> {
  const [target, setTarget] = useState<T | null>(null)
  const [refused, setRefused] = useState(false)
  const change = useSending<{ opening: T; by: string; note: string }>(
    (api, { opening, by, note }) => record(api, opening, by, note),
    (refusal) => {
      if (refusal.code === changedCode) setRefused(true)
    },
  )
  const { reset, send } = change

  const open = useCallback((next: T) => {
    reset()
    setRefused(false)
    setTarget(next)
  }, [reset])

  const close = useCallback(() => {
    reset()
    setTarget(null)
  }, [reset])

  const changed = target !== null && (refused || target.pin !== current(target))
  return {
    target,
    open,
    close,
    dismiss: reset,
    send: (by, note) => (target === null ? Promise.resolve(false) : send({ opening: target, by, note })),
    sending: change.sending,
    refusal: change.refusal,
    unavailable: changed ? CHANGED_WHILE_OPEN : undefined,
  }
}
