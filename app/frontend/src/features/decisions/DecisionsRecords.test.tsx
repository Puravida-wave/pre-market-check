import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { cellsOf, part } from '../../test/parts'
import { aFeedback, ATI_DECISION, BROKER_DECISION, UNRECORDED_DRAFT, UNRECORDED_EXPLANATION, UNRECORDED_HOLD, UNRECORDED_NOTE } from './test/answers'
import { decisions } from './test/decisionsPage'

const NOT_RECORDED = 'not recorded'
const NO_TIME = 'time not recorded'

/** The one row of a part whose record kept nothing: its first cell, the name of the row, says it is not recorded. */
const unrecordedRow = async (title: string) => {
  await screen.findByRole('region', { name: title })
  return part(title).getByRole('row', { name: /^not recorded/ })
}

describe('Record: a record that lacks keys says so, and never shows a blank or a 0', () => {
  it('says "not recorded" for the draft, the decision, who, their words and the time of a decision on a draft that kept none', async () => {
    decisions(aFeedback({ drafts: [UNRECORDED_DRAFT] }))
    const row = await unrecordedRow('Decisions on drafts')
    expect(row.querySelector('th')?.textContent).toBe(NOT_RECORDED)
    expect(cellsOf(row)).toEqual([NOT_RECORDED, NOT_RECORDED, NO_TIME, NOT_RECORDED, 'Yes'])
  })

  it('says "not recorded" for the item, the decision, the state, who, their words and the time of an answer that kept none', async () => {
    decisions(aFeedback({ explanations: [UNRECORDED_EXPLANATION] }))
    const row = await unrecordedRow('Answers to explanations')
    expect(row.querySelector('th')?.textContent).toBe(NOT_RECORDED)
    expect(cellsOf(row)).toEqual([NOT_RECORDED, NOT_RECORDED, NOT_RECORDED, NO_TIME, NOT_RECORDED, 'Yes'])
  })

  it('says "not recorded" for the market, the decision, who and the time of a hold or trade that kept none', async () => {
    decisions(aFeedback({ hold_or_trade: [UNRECORDED_HOLD] }))
    const row = await unrecordedRow('Holds and trades')
    expect(row.querySelector('th')?.textContent).toBe(NOT_RECORDED)
    expect(cellsOf(row)).toEqual([NOT_RECORDED, NOT_RECORDED, NO_TIME])
  })

  it('says "not recorded" for what it is about, the words, who and the time of a note that kept none', async () => {
    decisions(aFeedback({ notes: [UNRECORDED_NOTE] }))
    const row = await unrecordedRow('Feedback')
    expect(row.querySelector('th')?.textContent).toBe(NOT_RECORDED)
    expect(cellsOf(row)).toEqual([NOT_RECORDED, NOT_RECORDED, NO_TIME, NOT_RECORDED])
  })
})

describe('Record: a decision on a draft that is gone', () => {
  it('says the draft is gone, in the server\'s word, and never that its decision still covers the text', async () => {
    decisions(aFeedback({ drafts: [{ ...ATI_DECISION, standing: 'gone' }, BROKER_DECISION] }))
    await screen.findByRole('region', { name: 'Decisions on drafts' })
    const row = part('Decisions on drafts').getByRole('row', { name: /^ATI\.md/ })
    expect(cellsOf(row)).toContain('No: the draft is gone')
    expect(cellsOf(row)).not.toContain('Yes')
  })
})
