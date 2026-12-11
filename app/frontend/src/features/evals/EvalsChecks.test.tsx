import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { evalsScreen } from './test/evalsScreen'
import { cellsOf, dialogNamed, part, screenWords } from '../../test/parts'
import { anEvals } from './test/answers'

describe('Evals: the number check says each thing once', () => {
  const NOT_RUN = 'The number check has not run for this day yet.'

  it('says a number check that has not run in the server\'s one sentence, and not twice', async () => {
    evalsScreen(anEvals({ number_check: { status: 'none', sentence: NOT_RUN, failures: [] } }))
    expect(await screen.findByText(NOT_RUN)).toBeTruthy()
    expect(screenWords()).not.toContain('The number check not run.')
  })

  it('says a number check that ran as the status, then the server\'s sentence of it, and lists no failure when it has none', async () => {
    evalsScreen(anEvals())
    expect(await screen.findByText('The number check passed.')).toBeTruthy()
    expect(screenWords()).toContain('Every number in the findings is in its source row.')
    expect(part('Number check').queryByRole('table')).toBeNull()
  })

  it.each([
    ['fail', 'The number check failed.'],
    ['out_of_date', 'The number check out of date.'],
  ] as const)('says a number check that is %s in the check\'s own words', async (status, said) => {
    evalsScreen(anEvals({ number_check: { status, sentence: 'The findings changed after the check.', failures: [] } }))
    expect(await screen.findByText(said)).toBeTruthy()
  })

  it('lists each failure of the number check, as the cite check wrote it, and does not only count them', async () => {
    // What the server sends, key for key: each failure is a record of the cite check, as the engine wrote it.
    const failures = [
      { rule: 'numbers', where: 'findings.json', message: '12.5 is not in the evidence.' },
      { rule: 'numbers', where: 'Broker.md', message: '0.85 is not in the evidence.' },
    ]
    evalsScreen(anEvals({ number_check: { status: 'fail', sentence: 'Two numbers in the findings are not in their sources.', failures } }))
    await screen.findByText('Two numbers in the findings are not in their sources.')
    const check = part('Number check')
    expect(cellsOf(check.getByRole('row', { name: /^findings\.json/ }))).toEqual(['12.5 is not in the evidence.'])
    expect(cellsOf(check.getByRole('row', { name: /^Broker\.md/ }))).toEqual(['0.85 is not in the evidence.'])
    expect(screenWords()).not.toContain('It listed')
  })
})

describe('Evals: the path check', () => {
  it('counts the path check as it counted, and opens it whole in a dialog, each line for a person to read', async () => {
    evalsScreen(anEvals())
    await screen.findByText(/^This day was scored at/)
    expect(part('Path check').getByText('1 failed, 1 for information.', { exact: false }).textContent).toBe('1 passed, 1 failed, 1 for information.')
    fireEvent.click(part('Path check').getByRole('button', { name: 'Open the path check' }))
    expect((await dialogNamed('The path check')).getByText('Ran the engine before investigating')).toBeTruthy()
  })
})
