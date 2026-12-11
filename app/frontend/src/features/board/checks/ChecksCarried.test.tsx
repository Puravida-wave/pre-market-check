import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { dialogNamed } from '../../../test/parts'
import { aBlocker, aBoard, london, xetra } from '../test/answers'
import { checks, openCell, withBoard } from '../test/checksPage'
import { aMatrix, type Carried } from '../test/matrix'

const ITEM = '5:XLON_MD_Primary'
const NOTHING: Carried = { drafts: {}, blockers: {}, stops: [] }

/** A paragraph of the item that says exactly this: its words are spread over elements (a bold name), so it is found by its whole text. */
const says = (item: ReturnType<typeof within>, text: string) => {
  const spoken = (_content: string, element: Element | null) => element?.tagName === 'P' && element.textContent === text
  expect(item.getByText(spoken)).toBeTruthy()
}

/** The EU alert, opened, over a board and a table that say what they say of it: what carries the item is the cell's own, as the server gives it. */
async function alertOver(carried: Carried, board = aBoard(), market = 'London') {
  checks(withBoard(board), aMatrix(carried))
  await openCell(market, /XLON_MD_Primary, Critical, 07:42/)
  const result = await dialogNamed('Admiral alerts · EU')
  return { result, item: within(await result.findByRole('article', { name: ITEM })) }
}

describe('a result shows what the checks table says carries and stops its items, and joins nothing itself', () => {
  it('gives the blocker the cell carries for an item, its next step and the agents\' words about it, though the board lists none', async () => {
    const blocker = aBlocker({ owner: 'Broker', next_step: 'Ask again at 09:00.' })
    const { item } = await alertOver({ ...NOTHING, blockers: { [ITEM]: blocker } }, aBoard({ markets: [london({ blockers: [] })] }))
    says(item, 'Owner Platform Support · Next: Ask again at 09:00.')
    expect(item.getByText('Not looked into yet.')).toBeTruthy()
  })

  it('says nothing of a blocker for an item whose cell carries none, though the board lists one for it', async () => {
    const { item } = await alertOver(NOTHING)
    expect(item.queryByText(/Next:/)).toBeNull()
    expect(item.queryByText('Not looked into yet.')).toBeNull()
  })

  it('names the draft the cell gives for an item, as the server named it, and links to where it is decided', async () => {
    const { item } = await alertOver({ ...NOTHING, drafts: { [ITEM]: 'Broker.md' } })
    expect(item.getByText(/The draft Broker\.md carries it\./)).toBeTruthy()
    expect(item.getByRole('link', { name: 'Read and decide it under To decide' }).getAttribute('href')).toBe('#/to-decide')
  })

  it('says nothing of a draft when the cell gives none, though the morning has a draft for the item\'s owner', async () => {
    const { item } = await alertOver(NOTHING)
    expect(item.queryByText(/carries it/)).toBeNull()
  })

  it('offers hold or trade for the markets the cell says it stops, in its order, and for no other', async () => {
    const board = aBoard({ markets: [london(), xetra({ blockers: [aBlocker({ item: ITEM })] })] })
    const { result } = await alertOver({ ...NOTHING, stops: ['XETR', 'XLON'] }, board)
    expect(result.getAllByRole('group', { name: /^Hold or trade/ }).map((group) => group.getAttribute('aria-label'))).toEqual([
      'Hold or trade Xetra', 'Hold or trade London',
    ])
  })

  it('offers no hold or trade when the cell stops no market, though the board lists a blocker that blocks on London', async () => {
    const { result } = await alertOver(NOTHING)
    expect(result.queryByRole('group', { name: /^Hold or trade/ })).toBeNull()
    expect(screen.getByRole('dialog', { name: 'Admiral alerts · EU' })).toBeTruthy()
  })

  it('does not offer a market the cell stops when the board has dropped it, and invents none', async () => {
    const { result } = await alertOver({ ...NOTHING, stops: ['XLON'] }, aBoard({ markets: [xetra()] }), 'Xetra')
    expect(result.queryByRole('group', { name: /^Hold or trade/ })).toBeNull()
  })
})
