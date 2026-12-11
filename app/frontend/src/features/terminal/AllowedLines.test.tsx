import { fireEvent, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { AA, over, ratio, tokenColour } from '../../test/contrast'
import { declarationsOf } from '../../test/css'
import terminal from './terminal.css?raw'
import { printed } from './test/answers'
import { dock, lineInput, linesSent, opened, sendLine } from './test/terminalPage'

const STATUS = 'python3 -m premarket status practice'
const ASK = 'claude -p "<question>"'
const allowed = async () => within(await dock().findByRole('list', { name: 'Lines the guard allows' }))
const onTheLine = (words: string) => expect(lineInput()).toHaveProperty('value', words)

describe('the lines the guard allows, each a button that puts it on the input line', () => {
  it('names each line as a button, with the server\'s words for it beside it', async () => {
    await opened()
    const list = await allowed()
    expect(list.getByRole('button', { name: STATUS }).textContent).toBe(STATUS)
    expect(list.getByRole('button', { name: ASK })).toBeTruthy()
    expect(list.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      `${STATUS} where the day stands`,
      `${ASK} ask Claude a question about the day`,
    ])
  })

  it('puts the line on the input line and runs nothing, and the keyboard is in the input line, ready to change it', async () => {
    const page = await opened({ name: 'Ana Ruiz' })
    fireEvent.click((await allowed()).getByRole('button', { name: STATUS }))
    onTheLine(STATUS)
    expect(document.activeElement).toBe(lineInput())
    expect(linesSent(page)).toEqual([])
  })

  it('puts the next line in the place of the first, and a line put there runs only when it is sent, under the saved name', async () => {
    const page = await opened({ name: 'Ana Ruiz', answers: { 'POST /api/terminal': { json: printed() } } })
    const list = await allowed()
    fireEvent.click(list.getByRole('button', { name: STATUS }))
    fireEvent.click(list.getByRole('button', { name: ASK }))
    onTheLine(ASK)
    fireEvent.click(list.getByRole('button', { name: STATUS }))
    sendLine()
    await dock().findByText('Step 12 waits for a person.')
    expect(linesSent(page)).toEqual([{ line: STATUS, by: 'Ana Ruiz' }])
    onTheLine('')
  })

  it('is a plain button in the tab order that sends nothing of the form by itself, so Enter or Space on it is the click', async () => {
    await opened({ name: 'Ana Ruiz' })
    for (const button of (await allowed()).getAllByRole('button')) {
      expect(button.getAttribute('type')).toBe('button')
      expect(button.tabIndex).toBe(0)
      expect(button.hasAttribute('disabled')).toBe(false)
    }
  })

  it('still puts the line there while nobody has said who they are, and the input says why it waits', async () => {
    await opened()
    fireEvent.click((await allowed()).getByRole('button', { name: STATUS }))
    onTheLine(STATUS)
    expect(lineInput().hasAttribute('disabled')).toBe(true)
    expect(dock().getByText('Say who you are first: every line runs under a saved name.')).toBeTruthy()
  })
})

describe('the lines the guard allows, on the dark ground of the Terminal', () => {
  const ground = tokenColour('var(--term-panel)')
  const rule = (selector: string) => {
    const declared = declarationsOf(terminal, selector)
    if (declared === undefined) throw new Error(`terminal.css has no rule ${selector}.`)
    return declared
  }
  /** The ratio of what a rule paints its text with to what lies under the text: its own background laid over the panel, or the panel itself. */
  const contrastOf = (selector: string, colourOf = selector) => {
    const text = rule(colourOf).get('color')
    const background = rule(selector).get('background')
    if (text === undefined) throw new Error(`${colourOf} sets no colour.`)
    const under = background === undefined ? ground : over(tokenColour(background), ground)
    return ratio(over(tokenColour(text), under), under)
  }

  it('reads at 4.5 to 1 or better for each line, at rest', () => {
    expect(contrastOf('.dx-tm-command')).toBeGreaterThanOrEqual(AA)
  })

  it('reads at 4.5 to 1 or better for each line, under the pointer', () => {
    const hover = rule('.dx-tm-command:hover')
    const text = rule('.dx-tm-command').get('color')
    const background = hover.get('background')
    if (text === undefined || background === undefined) throw new Error('The line under the pointer sets no colour or no background.')
    const under = over(tokenColour(background), ground)
    expect(ratio(tokenColour(text), under)).toBeGreaterThanOrEqual(AA)
  })

  it('reads at 4.5 to 1 or better for the words beside each line and for the sentence above them', () => {
    expect(contrastOf('.dx-tm-allowed')).toBeGreaterThanOrEqual(AA)
    expect(contrastOf('.dx-tm-info')).toBeGreaterThanOrEqual(AA)
  })

  it('is not the pill of the page\'s own code: no light ground behind a line on the dark panel', () => {
    expect(rule('.dx-tm-command').get('background')).toMatch(/^var\(--(bar-hover|bar-here|term-bar)\)$/)
  })
})
