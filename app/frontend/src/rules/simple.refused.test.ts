import { describe, expect, it } from 'vitest'
import { isRecord } from '@shared/api/json'
import { answerOf, wholeMoments, type Recorded } from '../contract/test/recorded'
import { SCREEN_IDS } from './screens'
import { messageOf, refusalOpenedOn } from './simple.refused'

/** What the server said when it refused, as one recorded answer holds it. */
function saidIn(name: string): string {
  const { error } = answerOf(name)
  if (!isRecord(error) || typeof error.message !== 'string') throw new Error(`The recorded answer ${name} holds no message.`)
  return error.message
}

/** A recorded answer that is made for the test: nobody recorded it, and it says so by its name. */
const made = (answer: unknown): Recorded => ({ name: 'made.up', moment: 'made', method: 'GET', path: '/api/x', status: 409, sent: undefined, answer })

describe('what the server said to a screen, found from the recording and not from the page', () => {
  it('finds the message of the answer Today opens on, when the server refused it', () => {
    expect(refusalOpenedOn('nothing-ran', 'today')).toBe(saidIn('nothing-ran.board'))
  })

  it('finds it as the server said it: the whole message, both sentences', () => {
    expect(refusalOpenedOn('nothing-ran', 'today')).toBe('There is no run for practice yet, so there is nothing for the board to show. Run the checks first.')
  })

  it('finds nothing for a screen that opens on another answer, though the shell read the refused board for it too', () => {
    const others = SCREEN_IDS.filter((id) => id !== 'today')
    expect(others.map((id) => refusalOpenedOn('nothing-ran', id))).toEqual(others.map(() => null))
  })

  it('finds nothing at a moment where the server refused none of the answers the screens open on', () => {
    expect(SCREEN_IDS.map((id) => refusalOpenedOn('to-decide', id))).toEqual(SCREEN_IDS.map(() => null))
  })

  it('finds Today refused at some of the moments that hold a whole page, and not at all of them', () => {
    const refused = wholeMoments().filter((moment) => refusalOpenedOn(moment, 'today') !== null)
    expect(refused).toContain('nothing-ran')
    expect(refused).not.toContain('to-decide')
  })

  it('is an error for a screen the contract names no answer for', () => {
    expect(() => refusalOpenedOn('nothing-ran', 'nowhere')).toThrow('No place is named for a screen called nowhere.')
  })

  it('reads the message of a refusal', () => {
    expect(messageOf(made({ error: { code: 'no_run', message: 'Run the checks first.' } }))).toBe('Run the checks first.')
  })

  it.each([
    ['an answer with no error', { board: [] }],
    ['an error with no message', { error: { code: 'no_run' } }],
    ['an error whose message is not text', { error: { code: 'no_run', message: 409 } }],
    ['an answer that is not an object', 'no run'],
  ])('is an error, never a message of nothing, for %s', (_what, answer) => {
    expect(() => messageOf(made(answer))).toThrow(/holds no \{"error": \{"message"\}\}/)
  })
})
