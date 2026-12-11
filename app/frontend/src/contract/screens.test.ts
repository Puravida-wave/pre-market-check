// The eight screens, each drawn from what the real server answered, at every recorded moment that holds a whole page. What a screen must show is read
// from the recorded answer at the places the contract names (facts.ts): no market, no name and no number is written in a test.
import { describe, expect, it } from 'vitest'
import { SCREEN_IDS } from '../rules/screens'
import { factsOf, readBy, SHOWN } from './test/facts'
import { notShown, until, untilRead } from './test/page'
import { openOn, wholeMoments } from './test/real'
import { goTo } from './test/theirs'

const NOTHING_RAN = 'nothing-ran'
const TO_DECIDE = 'to-decide'
/** Before a run, nothing waits for a person, no input has been read and nothing has happened: To decide, Logs and Sources hold no fact yet (tab order). */
const NOTHING_BEFORE_A_RUN = ['to-decide', 'logs', 'sources']

/** Open one screen at one moment, and wait until it shows every fact of the answers recorded then, on any page of its tables. */
async function expectEveryFactShown(id: string, moment: string): Promise<void> {
  await openOn(moment, { hash: `/${id}` })
  await untilRead()
  await until(() => expect(notShown(factsOf(id, moment))).toEqual([]))
}

describe('the table of what each screen shows', () => {
  it('has a row for each of the eight screens and for nothing else', () => {
    expect(SCREEN_IDS).toHaveLength(8)
    expect(Object.keys(SHOWN).sort()).toEqual([...SCREEN_IDS].sort())
  })

  it('is recorded for a whole page before anything ran and on a morning to decide', () => {
    expect(wholeMoments()).toEqual(expect.arrayContaining([NOTHING_RAN, TO_DECIDE]))
  })

  it('finds a fact for every screen on a morning to decide, and before anything ran for every screen but the three that show what a run did', () => {
    expect(SCREEN_IDS.filter((id) => factsOf(id, TO_DECIDE).length === 0)).toEqual([])
    expect(SCREEN_IDS.filter((id) => factsOf(id, NOTHING_RAN).length === 0)).toEqual(NOTHING_BEFORE_A_RUN)
  })
})

for (const moment of wholeMoments()) {
  describe(`the screens on what the server answered at ${moment}`, () => {
    for (const id of SCREEN_IDS) {
      it(`${id} shows every fact the server sent`, () => expectEveryFactShown(id, moment))
    }

    it('the page asks the server for nothing it did not answer, on any of the eight screens', async () => {
      const http = await openOn(moment)
      for (const id of SCREEN_IDS) {
        await goTo(`#/${id}`)
        await until(() => expect(http.asked().filter((one) => one.startsWith(`GET /api/${readBy(id)}`))).not.toEqual([]))
      }
      expect(http.unanswered()).toEqual([])
    })
  })
}
