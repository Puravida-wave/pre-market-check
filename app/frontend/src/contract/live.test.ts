// The live log is asked for the way the page asks for it, so that what the server recorded for it can be asked again: with the day and no place to read
// on from, and, when the recording names one, from that cursor with the lines of the earlier read held.
import { describe, expect, it } from 'vitest'
import { aLive } from '../test/live'
import { READS } from './test/askReads'
import type { Recorded } from './test/recorded'
import { pageOver } from './test/theirs'

const recordedAt = (path: string): Recorded => (
  { name: 'checks-ran.live', moment: 'checks-ran', method: 'GET', path, status: 200, sent: undefined, answer: aLive() }
)

/** What the client asks the server, and what it hands back, for the live log of a recording. */
async function asking(path: string) {
  const ask = READS['GET /api/live']
  if (ask === undefined) throw new Error('askReads.ts names no call of the client for GET /api/live.')
  const page = pageOver({ 'GET /api/live': { json: aLive({ cursor: 'c2' }) } })
  const kept = await ask(page.api, recordedAt(path))
  return { asked: page.server.asked(), kept }
}

describe('the client asks for the live log of a recording', () => {
  it('asks for the day, with no place to read on from, when the recording has none', async () => {
    expect((await asking('/api/live?day=practice')).asked).toEqual(['GET /api/live?day=practice'])
  })

  it('asks from the cursor the recording names, as the page does once it holds the lines of an earlier read', async () => {
    expect((await asking('/api/live?day=practice&after=c1')).asked).toEqual(['GET /api/live?day=practice&after=c1'])
  })

  it('hands back what the page holds after the read: the cursor of the answer', async () => {
    expect((await asking('/api/live?day=practice')).kept).toMatchObject({ day: 'practice', cursor: 'c2' })
  })
})
