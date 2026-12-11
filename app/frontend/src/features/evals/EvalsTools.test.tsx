import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { evalsScreen } from './test/evalsScreen'
import { part } from '../../test/parts'
import { LATE_MS, tick } from '../../test/time'
import { aPathRun, aScoreRun } from '../tools/test/answers'
import { anEvals } from './test/answers'
import type { Evals } from './queries'

/** The two tools of this screen: where the button stands, what it asks the server, what the server says, and what the screen offers once the day has it. */
const TOOLS = [
  {
    button: 'Score this day',
    busy: 'Scoring the run…',
    on: 'Score',
    endpoint: '/api/tests/score',
    works: 'Scoring the run.',
    does: 'The code scores this day\'s run against its answer key, as ./pm score does: line by line, and never blended into one number. No AI and no cost.',
    answer: aScoreRun(),
    said: 'Scorecard: practice',
    before: anEvals({ score: null }),
    opens: 'Open the scorecard',
  },
  {
    button: 'Check the path',
    busy: 'Checking the path…',
    on: 'Path check',
    endpoint: '/api/tests/path',
    works: "Checking the path over the run's log.",
    does: 'The code reads the run\'s log and checks the path of the run, as ./pm path does: each step on its own line. No AI and no cost.',
    answer: aPathRun(),
    said: 'The path check did not pass. Nine separate lines, no blended score.',
    before: anEvals({ path: null }),
    opens: 'Open the path check',
  },
] as const

type Tool = (typeof TOOLS)[number]
const REFUSAL = { status: 403, json: { error: { code: 'person_not_saved', message: 'Dana Fox is not a saved person.' } } }

interface Options {
  search?: string
  /** What the server answers the tool: its own answer, unless a test says otherwise. */
  answer?: object
  /** How late the server answers the tool, on the test's fake clock. */
  delayMs?: number
}

/** The screen, with the tool's answer, and the evals as they stand until the tool has worked: then the day is scored and its path checked. */
function open(tool: Tool, { search = '', answer = { json: tool.answer }, delayMs }: Options = {}) {
  let worked = false
  const evals = (): { json: Evals } => ({ json: worked ? anEvals() : tool.before })
  const post = () => { worked = true; return { ...answer, delayMs } }
  return evalsScreen(tool.before, { search, answers: { 'GET /api/evals': evals, [`POST ${tool.endpoint}`]: post } })
}
const sentTo = (page: ReturnType<typeof open>, tool: Tool) =>
  page.server.seen.filter((one) => one.method === 'POST' && one.url.startsWith(tool.endpoint)).map((one) => one.body)
const press = async (tool: Tool) => {
  fireEvent.click(await within(await screen.findByRole('region', { name: tool.on })).findByRole('button', { name: tool.button }))
  return within(await screen.findByRole('dialog', { name: tool.button }))
}
const typeName = (dialog: ReturnType<typeof within>, name: string) => fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: name } })
const strip = async () => within(await screen.findByRole('status', { name: 'What the last tool said' }))
/** Waits for the strip under the bar to say this: while the tool works it says only that it does. */
const saidThat = async (text: string) => (await strip()).findByText(text, { exact: false })

for (const tool of TOOLS) {
  describe(`Evals: ${tool.button}`, () => {
    it('is the one main button of its part, and the part\'s other button is not', async () => {
      open(tool)
      await screen.findByRole('region', { name: tool.on })
      const mains = part(tool.on).getAllByRole('button').filter((button) => button.classList.contains('btn-primary'))
      expect(mains.map((button) => button.textContent)).toEqual([tool.button])
    })

    it('says what it does and sends nothing until its main button, and nothing when cancelled', async () => {
      const page = open(tool)
      const dialog = await press(tool)
      expect(dialog.getByText(tool.does)).toBeTruthy()
      typeName(dialog, 'Ana Ruiz')
      fireEvent.click(dialog.getByRole('button', { name: 'Cancel' }))
      await waitFor(() => expect(screen.queryByRole('dialog', { name: tool.button })).toBeNull())
      expect(sentTo(page, tool)).toEqual([])
    })

    it('runs for the day the address names under the name given, says what the server said, and reads the evals again', async () => {
      const page = open(tool, { search: '?day=best_case' })
      const dialog = await press(tool)
      typeName(dialog, 'Ana Ruiz')
      fireEvent.click(dialog.getByRole('button', { name: tool.button }))
      expect(await saidThat(tool.said)).toBeTruthy()
      expect(sentTo(page, tool)).toEqual([{ day: 'best_case', by: 'Ana Ruiz' }])
      expect(await part(tool.on).findByRole('button', { name: tool.opens })).toBeTruthy()
    })

    it('names no day when the address names none: the server then means the day the desk opened on', async () => {
      const page = open(tool)
      const dialog = await press(tool)
      typeName(dialog, 'Ana Ruiz')
      fireEvent.click(dialog.getByRole('button', { name: tool.button }))
      await saidThat(tool.said)
      expect(sentTo(page, tool)).toEqual([{ by: 'Ana Ruiz' }])
    })

    it('asks for a name before it sends, in words, and sends nothing without one', async () => {
      const page = open(tool)
      const dialog = await press(tool)
      fireEvent.click(dialog.getByRole('button', { name: tool.button }))
      expect((await dialog.findByRole('alert')).textContent).toBe('Type your name. A decision always needs a person.')
      expect(sentTo(page, tool)).toEqual([])
    })

    it('shows the server\'s own sentence when it is refused, and says it was refused', async () => {
      open(tool, { answer: REFUSAL })
      const dialog = await press(tool)
      typeName(dialog, 'Dana Fox')
      fireEvent.click(dialog.getByRole('button', { name: tool.button }))
      expect(await saidThat('Refused: Dana Fox is not a saved person.')).toBeTruthy()
    })
  })
}

for (const tool of TOOLS) {
  describe(`Evals: ${tool.button}, while it works`, () => {
    beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
    afterEach(() => vi.useRealTimers())

    it('says it is working, and is off while it works, with the reason a person can read', async () => {
      const page = open(tool, { delayMs: LATE_MS })
      const dialog = await press(tool)
      typeName(dialog, 'Ana Ruiz')
      fireEvent.click(dialog.getByRole('button', { name: tool.button }))
      expect(await saidThat(tool.works)).toBeTruthy()
      const button = part(tool.on).getByRole('button', { name: tool.busy })
      expect(button.getAttribute('aria-disabled')).toBe('true')
      expect(button.getAttribute('data-busy')).toBe('true')
      expect(button.getAttribute('title')).toBe('A tool is working: one runs at a time.')
      fireEvent.click(button)
      expect(screen.queryByRole('dialog', { name: tool.button })).toBeNull()
      expect(screen.queryByText(tool.said, { exact: false })).toBeNull()
      await tick(LATE_MS)
      await saidThat(tool.said)
      await waitFor(() => expect(part(tool.on).getByRole('button', { name: tool.button }).getAttribute('aria-disabled')).toBeNull())
      expect(sentTo(page, tool)).toHaveLength(1)
    })
  })
}

describe('Evals: one tool works at a time', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('keeps the other tool\'s button off while one works, without saying it is the one that works', async () => {
    const [score, path] = TOOLS
    open(score, { delayMs: LATE_MS })
    const dialog = await press(score)
    typeName(dialog, 'Ana Ruiz')
    fireEvent.click(dialog.getByRole('button', { name: score.button }))
    await saidThat(score.works)
    const other = part(path.on).getByRole('button', { name: path.button })
    expect(other.getAttribute('aria-disabled')).toBe('true')
    expect(other.hasAttribute('data-busy')).toBe(false)
    expect(other.getAttribute('title')).toBe('A tool is working: one runs at a time.')
  })
})
