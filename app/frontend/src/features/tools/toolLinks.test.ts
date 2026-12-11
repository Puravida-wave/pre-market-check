import { describe, expect, it } from 'vitest'
import { SCREENS } from '../../app/screens'
import { hrefOf } from '../../lib/hash'
import { awayFrom, MADE } from './toolLinks'

const EVERY_RESULT = Object.entries(MADE)

describe('the links of a tool\'s result, on the screen the person is on', () => {
  it('has tools to read, and screens to stand on', () => {
    expect(EVERY_RESULT.length).toBeGreaterThan(0)
    expect(SCREENS.length).toBeGreaterThan(0)
  })

  for (const { id } of SCREENS) {
    it(`draws no link to ${id} while the person is on ${id}, for any tool`, () => {
      for (const [tool, links] of EVERY_RESULT) {
        expect(awayFrom(links, id).map((link) => link.href), tool).not.toContain(hrefOf(id))
      }
    })

  }

  it('keeps the other links of a result, in their order: the checks, on Sources, lead to Today and the Logs', () => {
    expect(awayFrom(MADE.checks, 'sources').map((link) => link.words)).toEqual(['Open Today', 'Open the Logs'])
    expect(awayFrom(MADE.agents, 'today').map((link) => link.words)).toEqual(['Open To decide', 'Open the Logs'])
  })

  it('leaves the links as they are on a screen none of them leads to', () => {
    expect(awayFrom(MADE.checks, 'settings')).toEqual(MADE.checks)
  })

  it('leaves a link in the result of every tool on every screen: a result with no way on is not drawn', () => {
    for (const { id } of SCREENS) {
      for (const [tool, links] of EVERY_RESULT) expect(awayFrom(links, id).length, `${tool} on ${id}`).toBeGreaterThan(0)
    }
  })
})
