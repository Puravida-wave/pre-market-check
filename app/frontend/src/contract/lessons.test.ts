// The lessons of the workshop that rest on one moment of the recorded morning, each held on the answer the real server gave then. What is looked for
// is read from that answer. The words a test presses or looks for are the page's own labels and the contract's own sentences, named once below.
import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ask } from './test/ask'
import { notShown, pageWords, plain, until, untilRead } from './test/page'
import { textsAt, valuesAt } from './test/pick'
import { answerOf, openOn, recorded, refusals } from './test/real'
import { iAm, isRecord, startTool } from './test/theirs'

/** The contract's sentence for each mode (docs/dashboard/contract.md, the banner). */
const SANDBOX = "Sandbox. A copy of the morning. Nothing here reaches the desk's record."
const REAL = "Real. What you decide here goes on the desk's record."
/** The page's own labels: the main button of Run, the two buttons only the sandbox copy has, how a wall stands, and its words for a missing figure. */
const RUN_THE_CHECKS = 'Run the checks'
const LOAD_THE_SAVED_RUN = 'Load the saved run'
const SANDBOX_ONLY = [LOAD_THE_SAVED_RUN, 'Make the copy again']
const HOLDS = 'Holds'
const DOWN = 'Down'
const NOT_RECORDED = 'not recorded'
/** What the bar's button says of the person at the page: the name, the role as the desk labels it, and what a press does. */
const bar = (name: string, role: string): string => `${name}, ${role}. Change who you are`
/** A cost of nothing, however it is written: $0, $0.0, $0.00. */
const A_COST_OF_ZERO = /\$0(?:\.0+)?(?![\d.])/

const rowsAt = (name: string, path: string): Record<string, unknown>[] => valuesAt(answerOf(name), path).filter(isRecord)

/** The row of a table of the screen that holds a sentence. */
function rowWith(sentence: string): HTMLElement {
  const found = [...screen.getByRole('main').querySelectorAll('tr')].find((row) => plain(row.textContent ?? '').includes(plain(sentence)))
  if (found === undefined) throw new Error(`No row of the screen holds: ${sentence}`)
  return found
}

describe('read as text, and a blank stays missing, never 0', () => {
  it('hands the page every cell of a file as the server sent it, the empty ones empty', async () => {
    const file = recorded('nothing-ran.file')
    const cells = valuesAt(file.answer, 'rows[].cells[]')
    expect(cells).toContain('')
    const { kept } = await ask(file)
    expect(valuesAt(kept, 'rows[].cells[]')).toEqual(cells)
  })

  it('says "not recorded" for a run with no cost on record, and never shows a cost of 0', async () => {
    const runs = rowsAt('to-decide.logs', 'agent_runs[]')
    expect(runs.filter((run) => run.cost_usd === null)).not.toEqual([])
    expect(runs.filter((run) => typeof run.cost_usd === 'string')).not.toEqual([])
    await openOn('to-decide', { hash: '/run' })
    await untilRead()
    await until(() => expect(pageWords()).toContain(`cost ${NOT_RECORDED}`))
    expect(pageWords()).not.toMatch(A_COST_OF_ZERO)
  })
})

describe('text in the data is information, never an order', () => {
  it('shows what the agents wrote letter for letter, marks and all, and draws no picture and runs nothing from it', async () => {
    const written = textsAt(answerOf('to-confirm.morning'), 'decide.explanations[].explanation')
    expect(written.join(' ')).toMatch(/<\w+[^>]*>/)
    await openOn('to-confirm', { hash: '/to-decide' })
    await untilRead()
    await until(() => expect(notShown(written)).toEqual([]))
    expect(document.querySelectorAll('img, [onerror], script')).toHaveLength(0)
  })
})

describe('a rule in the prompt is a request; the guard is a lock', () => {
  it('reads a wall that is down differently from a wall that holds, each with the sentence the server gave', async () => {
    const walls = rowsAt('wall-down.controls', 'harness[]')
    await openOn('wall-down', { hash: '/settings' })
    await untilRead()
    const standing = (wall: Record<string, unknown>): string[] => {
      const row = within(rowWith(String(wall.sentence)))
      return [HOLDS, DOWN].filter((word) => row.queryByText(word) !== null)
    }
    const holds = new Set(walls.filter((wall) => wall.ok === true).map(standing).map(String))
    const down = new Set(walls.filter((wall) => wall.ok === false).map(standing).map(String))
    expect([[...holds], [...down]]).toEqual([[HOLDS], [DOWN]])
  })
})

describe('sandbox cannot be mistaken for the real record', () => {
  it.each(['nothing-ran', 'real'])("at %s the banner is the contract's sentence for its mode, and only the sandbox has its tools", async (moment) => {
    const real = textsAt(answerOf(`${moment}.meta`), 'mode').join() === 'real'
    await openOn(moment, { hash: '/settings' })
    await untilRead()
    expect(pageWords()).toContain(real ? REAL : SANDBOX)
    expect(pageWords()).not.toContain(real ? SANDBOX : REAL)
    for (const tool of SANDBOX_ONLY) expect(screen.queryAllByRole('button', { name: tool })).toHaveLength(real ? 0 : 1)
  })
})

describe('a person at the page sends what the real server took', () => {
  it('says who they are with the body the server saved', async () => {
    const said = recorded('to-decide.desk-analyst')
    const name = textsAt(said.sent, 'name').join()
    const role = textsAt(answerOf(`${said.moment}.meta`), `roles.${textsAt(said.sent, 'role').join()}.label`).join()
    const http = await openOn(said.moment, { hash: '/logs', changes: [said.name] })
    await iAm(name, bar(name, role))
    expect(http.sent()).toEqual([{ method: said.method, path: said.path, body: said.sent }])
    expect(http.unanswered().filter((one) => one.startsWith(said.method))).toEqual([])
  })

  it('runs the checks from the button of Run with the body the server took, and reads the morning again', async () => {
    const ran = recorded('checks-ran.checks')
    const http = await openOn('nothing-ran', { hash: '/run', changes: [ran.name] })
    await untilRead()
    http.moveTo(ran.moment)
    await startTool(RUN_THE_CHECKS, { by: textsAt(ran.sent, 'by').join() })
    await until(() => expect(http.sent()).toEqual([{ method: ran.method, path: ran.path, body: ran.sent }]))
    await until(() => expect(notShown(textsAt(ran.answer, 'lines[].summary'))).toEqual([]))
  })

  it("shows the server's own sentence when there is no saved run to load", async () => {
    const refused = refusals().filter((one) => textsAt(one.answer, 'error.code').join() === 'no_saved_run')
    expect(refused).toHaveLength(1)
    await openOn('nothing-ran', { hash: '/settings', changes: refused.map((one) => one.name) })
    await untilRead()
    fireEvent.click(screen.getByRole('button', { name: LOAD_THE_SAVED_RUN }))
    await until(() => expect(notShown(textsAt(refused[0]?.answer, 'error.message'))).toEqual([]))
  })
})
