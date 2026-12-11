import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ANA, TOM } from '../../../test/meta'
import { dialogNamed } from '../../../test/parts'
import { posted } from '../../../test/sent'
import { aBlocker, london } from '../test/answers'
import { openMarket } from '../test/boardPage'
import { asPerson, isMain, londonsChoice, newYorksResult } from '../test/holdPage'
import { HoldChoice } from './HoldChoice'

// docs/dashboard/contract.md, "What the page leaves out", 5: "On a market the main one is Hold while a blocker stands, and Trade only when nothing
// stops the market: the page never makes the riskier choice the easy one."
describe('Today: hold or trade a market a result stops, the first step', () => {
  it('makes Hold the main button while the blocker stands, for a person who may decide', async () => {
    const { hold, trade } = await londonsChoice(TOM)
    expect([isMain(hold), isMain(trade), hold.getAttribute('aria-disabled')]).toEqual([true, false, null])
  })

  it('draws the two alike, neither main, for a person who may not decide, and says who may and who this person is saved as', async () => {
    const { hold, trade, choice } = await londonsChoice(ANA)
    expect([isMain(hold), isMain(trade), hold.getAttribute('aria-disabled')]).toEqual([false, false, 'true'])
    expect(hold.getAttribute('aria-describedby')).toBe(trade.getAttribute('aria-describedby'))
    expect(choice.getByText("Only the Execution trader holds or trades London. You're saved as AOMC analyst.")).toBeTruthy()
  })

  it('says who may, and to say who you are first, while nobody has', async () => {
    const { hold, choice } = await londonsChoice(null)
    expect(hold.getAttribute('aria-disabled')).toBe('true')
    expect(choice.getByText('Only the Execution trader holds or trades London. Say who you are first.')).toBeTruthy()
  })

  it('turns both off, and says why in the server\'s terms, for a market that is not due yet', async () => {
    await asPerson(TOM)
    const choice = within((await newYorksResult()).getByRole('group', { name: 'Hold or trade New York' }))
    expect(choice.getByRole('button', { name: 'Hold New York' }).getAttribute('aria-disabled')).toBe('true')
    expect(choice.getByText('New York is not due yet, so there is nothing to hold or trade yet.')).toBeTruthy()
  })

  it('has Change who you are beside that line: it closes the result, opens the form of who you are, and sends nothing', async () => {
    const { page, choice } = await londonsChoice(ANA)
    fireEvent.click(choice.getByRole('button', { name: 'Change who you are' }))
    expect(await screen.findByRole('dialog', { name: 'Say who you are' })).toBeTruthy()
    expect(screen.queryByRole('dialog', { name: 'Admiral alerts · EU' })).toBeNull()
    expect(posted(page)).toEqual([])
  })

  it('has no Change who you are for a person whose role may decide', async () => {
    const { choice } = await londonsChoice(TOM)
    expect(choice.queryByRole('button', { name: 'Change who you are' })).toBeNull()
  })

  it('sends nothing when a button that is off is pressed', async () => {
    const { page, hold } = await londonsChoice(ANA)
    fireEvent.click(hold)
    expect(screen.queryByRole('dialog', { name: 'Hold London' })).toBeNull()
    expect(posted(page)).toEqual([])
  })

  it('offers hold or trade only for a market the result stops: a result that stops none has no buttons for one', async () => {
    await asPerson(TOM)
    fireEvent.click((await openMarket('London')).getByRole('button', { name: /BARC\.L: Reuters 301\.60/ }))
    await dialogNamed('Close prices · EU')
    expect(screen.queryByRole('group', { name: /^Hold or trade/ })).toBeNull()
  })
})

describe('Today: which of hold and trade is the main button', () => {
  const drawn = (market: ReturnType<typeof london>, why: string | null) => {
    render(<HoldChoice market={market} why={why} onChoose={() => undefined} />)
    const group = within(screen.getByRole('group', { name: `Hold or trade ${market.name}` }))
    return { hold: group.getByRole('button', { name: `Hold ${market.name}` }), trade: group.getByRole('button', { name: `Trade ${market.name}` }) }
  }

  it('is Hold while a blocker the server lists stands', () => {
    const { hold, trade } = drawn(london(), null)
    expect([isMain(hold), isMain(trade)]).toEqual([true, false])
  })

  it('is Trade only when no blocker stands, so the riskier choice is never the easy one', () => {
    const { hold, trade } = drawn(london({ blockers: [aBlocker({ blocks: false })] }), null)
    expect([isMain(hold), isMain(trade)]).toEqual([false, true])
  })

  it('is neither when the buttons are off, and both say why in the same words', () => {
    const { hold, trade } = drawn(london(), 'Only the Execution trader may decide hold or trade.')
    expect([isMain(hold), isMain(trade), hold.getAttribute('aria-disabled'), trade.getAttribute('aria-disabled')]).toEqual([false, false, 'true', 'true'])
    expect(screen.getByText('Only the Execution trader may decide hold or trade.').id).toBe(hold.getAttribute('aria-describedby'))
  })
})
