import { within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MORNING } from '../../test/logRows'
import { log, main, rowOf, sentences, showing, tableRows } from './test/logsPage'

const answer = () => document.querySelector('[data-first-answer]')?.textContent ?? ''

describe('Logs: one table of the day, oldest first', () => {
  it('opens with the sentence about the table, and has the six columns', async () => {
    await showing(MORNING)
    expect(answer()).toBe("Everything that happened on this day, in order: every read, every check, every AI step and every person's action.")
    expect(log().getAllByRole('columnheader').map((head) => head.textContent)).toEqual(['Time', 'Step', 'Who', 'What happened', 'Result', 'Reference'])
  })

  it('is the screen of the Logs tab, titled Logs', async () => {
    await showing(MORNING)
    expect(main().getByRole('heading', { level: 1, name: 'Logs' })).toBeTruthy()
  })

  it('draws every row the server gave, in the order the server gave them', async () => {
    await showing(MORNING)
    expect(sentences()).toEqual(MORNING.map((one) => one.text))
  })

  it('does not sort: a table the server gave newest first is drawn newest first', async () => {
    await showing([...MORNING].reverse())
    expect(sentences()).toEqual([...MORNING].reverse().map((one) => one.text))
  })

  it('says each part of a row as the server gave it: the time, the step, who, the result and the reference', async () => {
    await showing(MORNING)
    const read = rowOf('Read alerts_check.csv as of 07:45.')
    expect(read.getAllByRole('cell').map((cell) => cell.textContent)).toEqual([
      '07:45:02', '03 Load inputs', 'Code', 'Read alerts_check.csv as of 07:45.', 'ok', 'alerts_check.csv',
    ])
  })

  it('says not recorded for the step, the result and the reference a row has none of, never a blank or a dash', async () => {
    await showing(MORNING)
    expect(rowOf('The scheduler woke the recheck job.').getAllByText('not recorded')).toHaveLength(3)
  })

  it('marks who did a row with the shared mark in words: Code, AI and Person', async () => {
    await showing(MORNING)
    expect(rowOf('Handed ENG-003 to the systems helper.').getByText('AI')).toBeTruthy()
    expect(rowOf('Approved the draft to ATI.').getByText('Person')).toBeTruthy()
    expect(rowOf('Read alerts_check.csv as of 07:45.').getByText('Code')).toBeTruthy()
  })

  it('says in words that the guard blocked a row, and not by its look alone', async () => {
    await showing(MORNING)
    expect(rowOf('Tried to approve the Platform Support draft, and the guard refused.').getByText('blocked')).toBeTruthy()
  })

  it('says that no row answers when the server gave none, and keeps the note about the log', async () => {
    await showing([])
    expect(tableRows()).toHaveLength(0)
    expect(log().getByText('No row of the log answers to this.')).toBeTruthy()
    expect(log().getByText('Every row is kept unchanged with the day. Newest at the top.')).toBeTruthy()
  })

  it('says what the server could not read of the log, in its own sentence with the part named, above the table', async () => {
    await showing(MORNING, { logs: { problems: [{ part: 'desk', sentence: '2 lines of the desk log could not be read and were left out.' }] } })
    const unread = within(main().getByRole('list', { name: 'What could not be read' }))
    expect(unread.getByText('desk: 2 lines of the desk log could not be read and were left out.')).toBeTruthy()
    expect(sentences()).toEqual(MORNING.map((one) => one.text))
  })
})
