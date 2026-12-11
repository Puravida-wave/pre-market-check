import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { evalsScreen } from './test/evalsScreen'
import { cellsOf, dialogNamed, part, screenWords } from '../../test/parts'
import { aJudgeLabelled, aLabels, anAgreement, anEvals } from './test/answers'

const GRADER = "The AI grader's marks"

describe('Evals: the AI grader\'s marks, advice a person can read', () => {
  it('shows the grader\'s marks as advice, opened whole in a dialog', async () => {
    evalsScreen(anEvals())
    await screen.findByText(/^This day was scored at/)
    expect(part(GRADER).getByText('Advice from the AI grader. It never holds a finding.')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: "Open the grader's marks" }))
    const marks = await dialogNamed(GRADER)
    expect(marks.getByText('graded draft passed every question.', { exact: false }).textContent).toBe('0 of 1 graded draft passed every question.')
  })

  it('says the grader has not marked a day, and names no label, when there is no judge', async () => {
    evalsScreen(anEvals({ judge: null }))
    expect(await screen.findByText('The AI grader has not marked this day.')).toBeTruthy()
    expect(screen.queryByRole('button', { name: "Open the grader's marks" })).toBeNull()
    expect(screenWords()).not.toContain('Nobody has labelled')
  })
})

describe('Evals: what people marked, and how far the grader agrees', () => {
  it('says how a person records a disagreement when nobody has labelled, with the command for this day', async () => {
    evalsScreen(anEvals())
    expect(await screen.findByText('./pm judge label practice <draft> <criterion> pass|fail --by <name>')).toBeTruthy()
    expect(screenWords()).toContain('Nobody has labelled a mark yet. To record a disagreement, a person runs')
  })

  it('shows the agreement exactly as the server measured it, with its reason, and each mark a person gave with who gave it', async () => {
    evalsScreen(anEvals({ judge: aJudgeLabelled(aLabels({ agreement: anAgreement({ overall_agreement: 0.8333333333333334 }) })) }))
    expect(await screen.findByText('Agreement between people and the grader: 0.8333333333333334.')).toBeTruthy()
    expect(part(GRADER).getByText('Too few labels.')).toBeTruthy()
    expect(cellsOf(part(GRADER).getByRole('row', { name: /^Broker\.md/ }))).toEqual(['facts_cited', 'fail', 'Ana Ruiz', '2026-11-04 08:05:00Z', 'Wrong owner.'])
  })

  it.each([
    ['no calibration', null],
    ['a calibration that could tell no figure', anAgreement({ overall_agreement: null })],
  ])('says the agreement is not recorded, and not 0, when the server has %s', async (_, agreement) => {
    evalsScreen(anEvals({ judge: aJudgeLabelled(aLabels({ agreement })) }))
    expect(await screen.findByText('Agreement between people and the grader: not recorded.')).toBeTruthy()
  })
})
