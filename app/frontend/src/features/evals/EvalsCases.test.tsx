import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { evalsScreen } from './test/evalsScreen'
import { cellsOf, part } from '../../test/parts'
import { aCase, anEvals } from './test/answers'

const SCORED = /^This day was scored at/

describe('Evals: the cases, every day under inputs/', () => {
  it('lists a day of the inputs as a case, with whether it ran, whether it has a key and how it scored', async () => {
    evalsScreen(anEvals())
    await screen.findByText(SCORED)
    const cases = part('Cases')
    expect(cases.getAllByRole('columnheader').map((head) => head.textContent)).toEqual(['Day', 'About', 'Ran', 'Answer key', 'Items', 'Score'])
    expect(cellsOf(cases.getByRole('row', { name: /^practice/ }))).toEqual([
      "The workshop's morning", 'Yes, judged at 07:45', 'Yes',
      '46 completed, 13 missing evidence, 2 known explanation, 8 discrepancy, 5 not applicable, 8 not yet due', 'Findings with the right state 4 of 5',
    ])
    expect(cellsOf(cases.getByRole('row', { name: /^best_case/ }))).toEqual(['A clean morning', 'Not yet', 'Yes', 'Not counted', 'Not scored yet'])
    expect(cellsOf(cases.getByRole('row', { name: /^held_out/ }))[2]).toBe('No')
  })

  it('counts a case\'s items by state, each in words, as the server counted them, and joins the score lines with a dot', async () => {
    const lines = [{ label: 'Engine check states', got: 18, of: 18 }, { label: 'Engine item states', got: 82, of: 82 }]
    evalsScreen(anEvals({ cases: [aCase({ item_counts: { completed: 46, missing_evidence: 13 }, score_lines: lines })] }))
    await screen.findByText(SCORED)
    expect(cellsOf(part('Cases').getByRole('row', { name: /^practice/ })).slice(3)).toEqual([
      '46 completed, 13 missing evidence', 'Engine check states 18 of 18 · Engine item states 82 of 82',
    ])
  })

  it('says "A day of the desk" for a day with nothing written about it', async () => {
    evalsScreen(anEvals({ cases: [aCase({ about: null })] }))
    await screen.findByText(SCORED)
    expect(cellsOf(part('Cases').getByRole('row', { name: /^practice/ }))[0]).toBe('A day of the desk')
  })

  it('says no day is under inputs/ rather than draw an empty table', async () => {
    evalsScreen(anEvals({ cases: [] }))
    await screen.findByText(SCORED)
    expect(part('Cases').getByText('No day is under inputs/.')).toBeTruthy()
    expect(part('Cases').queryByRole('table')).toBeNull()
  })

  it('shows 25 cases at a time', async () => {
    evalsScreen(anEvals({ cases: Array.from({ length: 30 }, (_, at) => aCase({ day: `day-${at}` })) }))
    await screen.findByText(SCORED)
    expect(part('Cases').getAllByRole('row')).toHaveLength(26)
    fireEvent.click(part('Cases').getByRole('button', { name: 'Next 25' }))
    expect(part('Cases').getAllByRole('row')).toHaveLength(6)
  })
})
