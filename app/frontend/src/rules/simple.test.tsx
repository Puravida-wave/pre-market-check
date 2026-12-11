import { expectFound, expectNone } from '@shared/rules/prove'
import { describe, expect, it } from 'vitest'
import { wholeMoments } from '../contract/test/recorded'
import { seeScreen } from '../contract/test/seeScreen'
import { SCREEN_IDS } from './screens'
import { LIMITS, type Limit } from './simple.limits'
import type { Seen } from './simple.seen'

/** What opening every screen at every moment may take, in milliseconds: a screen is drawn, read and pressed through its pages a hundred times over. */
const COUNTING_MS = 900_000

/** Every screen of the route table at every moment of the recorded morning that holds a whole page, as it opens and with each "Next 25" pressed. */
async function seeEverything(): Promise<Seen[]> {
  const everything: Seen[] = []
  for (const moment of wholeMoments()) {
    for (const screen of SCREEN_IDS) everything.push(await seeScreen(moment, screen))
  }
  return everything
}

/** They are opened once, by the first test that counts them: the page can only be drawn inside a test. */
let everyScreen: Promise<Seen[]> | undefined
const counted = (): Promise<Seen[]> => (everyScreen ??= seeEverything())

/** Every screen at every moment that breaks a limit, as `#/screen at moment  the limit  (what was counted)`. */
function offending(everything: readonly Seen[], limit: Limit): string[] {
  return everything.flatMap((seen) => {
    const what = limit.found(seen)
    return what === undefined ? [] : [`#/${seen.screen} at ${seen.moment}  ${limit.sentence}  (${what})`]
  })
}

describe('what the page leaves out, counted on every screen at every recorded moment', { timeout: COUNTING_MS }, () => {
  it('has recorded moments and screens to count', () => {
    expectFound('recorded moment that holds a whole page', wholeMoments().length)
    expectFound('screen in the route table', SCREEN_IDS.length)
  })

  it('opens a screen on an answer the server refused, so the refusal side of the first-answer limit is counted', async () => {
    expectFound('screen opened on an answer the server refused', (await counted()).filter((seen) => seen.refused !== null).length)
  })

  it('opens screens on a morning with drafts to decide, so the words of the middle column are counted', async () => {
    expectFound('screen opened on a morning with drafts to decide', (await counted()).filter((seen) => seen.draftsWait).length)
  })

  it('opens every screen at every moment', async () => {
    expect(await counted()).toHaveLength(wholeMoments().length * SCREEN_IDS.length)
  })

  for (const limit of LIMITS) {
    it(`${limit.number}. ${limit.sentence}`, async () => expectNone(offending(await counted(), limit)))
  }
})
