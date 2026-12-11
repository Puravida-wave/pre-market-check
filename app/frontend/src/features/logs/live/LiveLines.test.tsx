import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { LiveLine } from '../../../api/live'
import { aLive, aLiveLine, aRunning, printedLines } from '../../../test/live'
import { aProcess } from '../../../test/processes'
import { log, openLive, waitForLog } from './test/livePage'

/** The line of the log that says this, as one block: its time, its chip and its words. */
const lineOf = (text: string) => within(screen.getByText(text).closest('[data-source]') ?? document.body)

const serving = (lines: LiveLine[]) => openLive({ live: aLive({ lines }) })

describe('the lines of the live log, as a terminal draws them', () => {
  it('has the oldest line at the top and the newest at the foot, in the order the server gave them, and sorts nothing', async () => {
    serving(printedLines(1, 4))
    await waitForLog()
    const said = log().getAllByText(/^Printed line/).map((line) => line.textContent)
    expect(said).toEqual(['Printed line 1.', 'Printed line 2.', 'Printed line 3.', 'Printed line 4.'])
  })

  it('says the time of a line as HH:MM:SS UTC, and that it was not recorded when the line has none, never a blank', async () => {
    serving([
      aLiveLine({ id: 'a', at: '2026-11-04T07:45:02Z', text: 'Read alerts_check.csv.' }),
      aLiveLine({ id: 'b', at: null, text: 'A line with no time.' }),
    ])
    await waitForLog()
    expect(lineOf('Read alerts_check.csv.').getByText('07:45:02')).toBeTruthy()
    expect(lineOf('A line with no time.').getByText('not recorded')).toBeTruthy()
  })

  it.each<[string, Partial<LiveLine>, string[]]>([
    ['the code of a step', { source: 'step' }, ['Code']],
    ['the App\'s own word on a process', { source: 'process' }, ['Code']],
    ['an agent, by its name', { source: 'agent', who: 'Chief' }, ['AI', 'Chief']],
    ['a person at the desk, by their name', { source: 'desk', who: 'Ana Ruiz' }, ['Person', 'Ana Ruiz']],
    ['a call the guard allowed, with the agent that made it', { source: 'guard', tone: 'info', who: 'Chief' }, ['Guard allowed', 'Chief']],
    ['a call the guard blocked', { source: 'guard', tone: 'blocked' }, ['Guard blocked']],
    ['the stop check, which is code', { source: 'hook', who: 'stop check' }, ['Code', 'stop check']],
    ['what a process printed', { source: 'output', process: 'p1' }, ['Output']],
  ])('has a small chip for %s', async (_what, patch, words) => {
    serving([aLiveLine({ text: 'The words of the line.', ...patch })])
    await waitForLog()
    for (const word of words) expect(lineOf('The words of the line.').getByText(word)).toBeTruthy()
  })

  it('says in words, and not by colour alone, that a line failed or is done', async () => {
    serving([aLiveLine({ id: 'a', text: 'Could not read the file.', tone: 'failed' }), aLiveLine({ id: 'b', text: 'Wrote the record.', tone: 'done' })])
    await waitForLog()
    expect(lineOf('Could not read the file.').getByText('failed').classList.contains('sr-only')).toBe(false)
    expect(lineOf('Wrote the record.').getByText('done').classList.contains('sr-only')).toBe(false)
  })

  it('says nothing of the tone of a plain line', async () => {
    serving([aLiveLine({ text: 'Read the data.', tone: 'info' })])
    await waitForLog()
    expect(lineOf('Read the data.').queryByText('info')).toBeNull()
  })
})

describe('a line that names nobody', () => {
  it('has the word of its source and no name beside it', async () => {
    serving([aLiveLine({ source: 'agent', who: null, text: 'The agent is reading.' })])
    await waitForLog()
    expect(lineOf('The agent is reading.').getByText('AI').parentElement?.querySelector('.dx-live-name')).toBeNull()
  })
})

describe('the title of a process, once where the process changes', () => {
  const lines = [
    aLiveLine({ id: 'a', process: 'p1', text: 'First of the checks.' }),
    aLiveLine({ id: 'b', process: 'p1', text: 'Second of the checks.' }),
    aLiveLine({ id: 'c', process: null, source: 'desk', text: 'A person approved.' }),
    aLiveLine({ id: 'd', process: 'p2', text: 'First of the agents.' }),
    aLiveLine({ id: 'e', process: 'p1', text: 'Third of the checks.' }),
  ]
  const processes = [aProcess({ id: 'p1', title: 'Run the checks' }), aProcess({ id: 'p2', kind: 'agents', title: 'Run of the agents' })]

  it('carries the title on the first line of a process and again where the process comes back, and on no line between', async () => {
    openLive({ live: aLive({ lines }), processes })
    await waitForLog()
    expect(await log().findAllByText('Run the checks')).toHaveLength(2)
    expect(log().getAllByText('Run of the agents')).toHaveLength(1)
    expect(lineOf('First of the checks.').getByText('Run the checks')).toBeTruthy()
    expect(lineOf('Second of the checks.').queryByText('Run the checks')).toBeNull()
    expect(lineOf('Third of the checks.').getByText('Run the checks')).toBeTruthy()
  })

  it('takes the title of a process that runs from the strip of what runs, which names it', async () => {
    openLive({ live: aLive({ lines, running: [aRunning({ process: 'p2', title: 'Run of the agents now' })] }), processes })
    await waitForLog()
    expect(lineOf('First of the agents.').getByText('Run of the agents now')).toBeTruthy()
  })

  it('draws no title for a process nobody names, and invents none', async () => {
    openLive({ live: aLive({ lines: lines.slice(0, 2) }) })
    await waitForLog()
    expect(log().queryByText('Run the checks')).toBeNull()
  })
})

describe('the line that says what the server let go', () => {
  it('says how many lines were let go, once, before the lines that came after', async () => {
    openLive({ live: aLive({ lines: printedLines(10, 11), missed: 7 }) })
    await waitForLog()
    const texts = log().getAllByText(/^(Printed line|7 lines were let go)/).map((line) => line.textContent)
    expect(texts).toEqual(['7 lines were let go.', 'Printed line 10.', 'Printed line 11.'])
  })

  it('says one line was let go in the singular', async () => {
    openLive({ live: aLive({ lines: printedLines(10, 10), missed: 1 }) })
    expect(await screen.findByText('1 line was let go.')).toBeTruthy()
  })
})
