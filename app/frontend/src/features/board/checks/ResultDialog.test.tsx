import { within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { aMorning, anItem } from '../../../test/morning'
import { dialogNamed } from '../../../test/parts'
import { LATE_MS, tick } from '../../../test/time'
import { aBlocker, aBoard, xetra } from '../test/answers'
import { checks, openCell, withBoard } from '../test/checksPage'
import { aMatrix } from '../test/matrix'

/** A paragraph of the result that says exactly this: its words are spread over elements (a badge, a bold name), so it is found by its whole text. */
const expectSays = (within_: ReturnType<typeof within>, text: string) => {
  const spoken = (_content: string, element: Element | null) => element?.tagName === 'P' && element.textContent === text
  expect(within_.getByText(spoken)).toBeTruthy()
}

describe('a result, opened from a check in a market\'s panel', () => {
  it('is a dialog titled by the check and the region, which reads the board and the morning for what it rests on', async () => {
    const page = checks(withBoard())
    await openCell('London', /XLON_MD_Primary, Critical, 07:42/)
    await dialogNamed('Admiral alerts · EU')
    expect(page.server.asked()).toEqual(expect.arrayContaining(['GET /api/morning', 'GET /api/board']))
  })

  it('names, for each item, its state, what was observed against what was expected, the rows it rests on, and its owner and next step', async () => {
    checks(withBoard())
    await openCell('London', /XLON_MD_Primary, Critical, 07:42/)
    const result = await dialogNamed('Admiral alerts · EU')
    const item = within(await result.findByRole('article', { name: '5:XLON_MD_Primary' }))
    expect(item.getByText('discrepancy')).toBeTruthy()
    expect(item.getByText(/Decided by check 5, alerts\./)).toBeTruthy()
    expectSays(item, 'Observed: Critical alert (Feed), not acknowledged. Expected: acknowledged within 15 minutes.')
    expectSays(item, 'Rows: alerts_check.csv · line 2')
    expectSays(item, 'Owner Platform Support · Next: Platform Support looks into it and checks again in 15 minutes.')
  })

  it('says "missing", and "not set", for what the run left blank, and never leaves a gap or a 0', async () => {
    checks(withBoard())
    await openCell('London', /BARC\.L: Reuters 301\.60/)
    const item = within(await (await dialogNamed('Close prices · EU')).findByRole('article', { name: '1:BARC.L' }))
    expectSays(item, 'Observed: missing. Expected: missing.')
    expectSays(item, 'Rows: none cited')
  })

  it('says the owner is not set when the run names none', async () => {
    const morning = aMorning()
    checks(withBoard(aBoard(), morning))
    await openCell('Tokyo', /7203\.T: Reuters 2895\.0/)
    const item = within(await (await dialogNamed('Close prices · APAC')).findByRole('article', { name: '1:7203.T' }))
    expectSays(item, 'Owner not set')
  })

  it('says the run lists no such item when the morning has none with that id', async () => {
    const morning = aMorning()
    morning.morning.items = morning.morning.items.filter((one) => one.item_id !== '5:XLON_MD_Primary')
    checks(withBoard(aBoard(), morning))
    await openCell('London', /XLON_MD_Primary, Critical, 07:42/)
    expect(await (await dialogNamed('Admiral alerts · EU')).findByText('The run lists no item 5:XLON_MD_Primary.')).toBeTruthy()
  })

  it('leads from an item to the draft written to its owner, which is decided under To decide, and links to it', async () => {
    checks(withBoard())
    await openCell('London', /XLON_MD_Primary, Critical, 07:42/)
    const item = within(await (await dialogNamed('Admiral alerts · EU')).findByRole('article', { name: '5:XLON_MD_Primary' }))
    expect(item.getByText(/The draft Platform Support\.md carries it\./)).toBeTruthy()
    expect(item.getByRole('link', { name: 'Read and decide it under To decide' }).getAttribute('href')).toBe('#/to-decide')
  })

  it('says nothing of a draft when the item\'s owner has none', async () => {
    checks(withBoard())
    await openCell('London', /BARC\.L: Reuters 301\.60/)
    const item = within(await (await dialogNamed('Close prices · EU')).findByRole('article', { name: '1:BARC.L' }))
    expect(item.queryByText(/carries it/)).toBeNull()
  })
})

describe('what the agents said of a result, apart from what code said', () => {
  const noteOn = async (blocker: Parameters<typeof aBlocker>[0]) => {
    checks(withBoard(), aMatrix({ drafts: {}, blockers: { '5:XLON_MD_Primary': aBlocker(blocker) }, stops: ['XLON'] }))
    await openCell('London', /XLON_MD_Primary, Critical, 07:42/)
    return within(await (await dialogNamed('Admiral alerts · EU')).findByRole('article', { name: '5:XLON_MD_Primary' }))
  }

  it('shows the note in the AI\'s mark, with the chip that says code\'s number check stands behind it, only while the check does', async () => {
    const item = await noteOn({ agent_note: 'The primary feed has been down since 07:42.', note_checked: true, looked_into: true })
    expect(item.getByText('The primary feed has been down since 07:42.')).toBeTruthy()
    expect(item.getByText('AI')).toBeTruthy()
    expect(item.getByText('Code · number check stands behind it')).toBeTruthy()
  })

  it('says why there is no note when the number check does not stand behind it, in the server\'s own words, and shows no words of the agents', async () => {
    const held = 'This note is out of date: the borrow limit was not set and is now 0.85.'
    const item = await noteOn({ agent_note: 'Unchecked words.', note_checked: false, note_held: held, looked_into: true })
    expect(item.getByText(held)).toBeTruthy()
    expect(item.queryByText('Unchecked words.')).toBeNull()
  })

  it('says the agents wrote about it and the note is not shown until it passes the number check', async () => {
    const item = await noteOn({ agent_note: 'Unchecked words.', note_checked: false, looked_into: true })
    expect(item.getByText('The agents wrote about this. Their note has not passed the number check, so it is not shown.')).toBeTruthy()
    expect(item.queryByText('Unchecked words.')).toBeNull()
  })

  it('says the item was not looked into yet when the agents wrote nothing about it', async () => {
    const item = await noteOn({})
    expect(item.getByText('Not looked into yet.')).toBeTruthy()
  })

  it('reads an item that no market lists a blocker for, and says nothing of notes it has none of', async () => {
    const items = [anItem({ item_id: '5:XLON_MD_Primary', owner: 'Platform Support' })]
    const board = aBoard({ markets: [xetra()] })
    checks(withBoard(board, aMorning({ morning: { ...aMorning().morning, items } })), aMatrix({ drafts: {}, blockers: {}, stops: [] }))
    await openCell('Xetra', /XLON_MD_Primary, Critical, 07:42/)
    const item = within(await (await dialogNamed('Admiral alerts · EU')).findByRole('article', { name: '5:XLON_MD_Primary' }))
    expect(item.queryByText('Not looked into yet.')).toBeNull()
  })
})

describe('a result, opened before the morning is read', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says the morning is being read while it is, and shows the items when it has been', async () => {
    checks({ ...withBoard(), 'GET /api/morning': { json: aMorning(), delayMs: LATE_MS } })
    await openCell('London', /XLON_MD_Primary, Critical, 07:42/)
    const result = await dialogNamed('Admiral alerts · EU')
    expect(result.getByText('The morning is being read: the items come when it is.')).toBeTruthy()
    expect(result.queryByRole('article', { name: '5:XLON_MD_Primary' })).toBeNull()
    await tick(LATE_MS)
    expect(await result.findByRole('article', { name: '5:XLON_MD_Primary' })).toBeTruthy()
  })
})
