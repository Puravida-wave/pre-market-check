// Draws one screen on the answers recorded at one moment and counts what a person sees on it, for the limits of the contract (rules/simple.limits.ts).
import { cleanup, waitFor } from '@testing-library/react'
import { expect } from 'vitest'
import { roomOf } from '../../rules/screens'
import { pressNext } from '../../rules/simple.pages'
import { measure } from '../../rules/simple.reading'
import { refusalOpenedOn } from '../../rules/simple.refused'
import type { Seen } from '../../rules/simple.seen'
import { openOn } from './openOn'
import { answerOf } from './recorded'
import { isRecord } from './theirs'

/** How long a screen has to say its first sentence after the server has answered. */
const FIRST_ANSWER_WITHIN_MS = 4000

/** A part of a screen that is still being read says so in a line of its own (components/ReadingLine.tsx). */
const STILL_READING = 'main .dx-part-reading'

/**
 * A screen has said what it will say when it gives its first answer and no part of it is still being read, or when it says that it could not read: an
 * alert is the end of waiting. A screen that reads its parts apart from its first answer (Today reads the markets and the clock) is counted whole.
 */
async function untilItSpeaks(): Promise<void> {
  const answer = (): string => document.querySelector('[data-first-answer]')?.textContent ?? ''
  const read = (): boolean => answer() !== '' && document.querySelector(STILL_READING) === null
  const spoken = (): void => expect(read() || document.querySelector('[role="alert"]') !== null).toBe(true)
  await waitFor(spoken, { timeout: FIRST_ANSWER_WITHIN_MS }).catch(() => undefined)
}

/** Does the morning recorded at this moment have drafts to decide: `morning.waiting.drafts` of GET /api/morning names one or more. */
export function draftsWaitAt(moment: string): boolean {
  const { morning } = answerOf(`${moment}.morning`)
  const waiting = isRecord(morning) ? morning.waiting : undefined
  return isRecord(waiting) && Array.isArray(waiting.drafts) && waiting.drafts.length > 0
}

/**
 * Draw a screen on what the server answered at a moment and count it: as it opens, and with each "Next 25" pressed. A screen that never answers is counted
 * as it stands: its first sentence says so.
 */
export async function seeScreen(moment: string, screen: string): Promise<Seen> {
  await openOn(moment, { hash: `/${screen}` })
  await untilItSpeaks()
  const body = document.querySelector('main')
  const opened = measure(document)
  const pages = body === null ? [] : await pressNext(body)
  cleanup()
  return { moment, screen, room: roomOf(screen), opened, pages, draftsWait: draftsWaitAt(moment), refused: refusalOpenedOn(moment, screen) }
}
