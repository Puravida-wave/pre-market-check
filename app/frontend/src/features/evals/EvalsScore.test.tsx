import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { evalsScreen } from './test/evalsScreen'
import { cellsOf, dialogNamed, part, screenWords } from '../../test/parts'
import { aScore, anEvals } from './test/answers'

const THE_RUN_ON_RECORD = 'The score is of the run on record, practice-20261201T213652Z.'
const AN_EARLIER_RUN = 'The score is of an earlier run, practice-20261130T081500Z: the run on record is practice-20261201T213652Z.'
const EARLIER_LEAD = 'This score is of an earlier run.'

describe('Evals: the score, line by line', () => {
  it('shows each line of the score on its own, as got of what there was, and adds nothing up', async () => {
    evalsScreen(anEvals())
    await screen.findByText(/^This day was scored at/)
    const score = part('Score')
    expect(cellsOf(score.getByRole('row', { name: /^Findings with the right state/ }))).toEqual(['4', '5'])
    expect(cellsOf(score.getByRole('row', { name: /^Findings with the right owner/ }))).toEqual(['5', '5'])
    expect(cellsOf(score.getByRole('row', { name: /^Drafts sourced/ }))).toEqual(['3', '3'])
    expect(screenWords()).not.toMatch(/12 of 13|92|%/)
  })

  it('says the server\'s sentence for which run the score is of, as given, once', async () => {
    evalsScreen(anEvals())
    await screen.findByText(/^This day was scored at/)
    expect(part('Score').getAllByText(THE_RUN_ON_RECORD)).toHaveLength(1)
    expect(part('Score').queryByText(EARLIER_LEAD)).toBeNull()
  })

  it('says plainly that the score is of an earlier run, in the look of the number check that is out of date, then the server\'s sentence', async () => {
    evalsScreen(anEvals({ score: aScore({ current: false, run_id: 'practice-20261130T081500Z', sentence: AN_EARLIER_RUN }) }))
    await screen.findByText(/^This day was scored at/)
    const lead = part('Score').getByText(EARLIER_LEAD)
    expect(lead.tagName).toBe('B')
    expect(lead.parentElement?.textContent).toBe(`${EARLIER_LEAD} ${AN_EARLIER_RUN}`)
  })

  it('says only the server\'s sentence when it cannot tell whether the score is of the run on record', async () => {
    const told = 'The scorecard names no run, so it is not known which run it scored.'
    evalsScreen(anEvals({ score: aScore({ current: null, run_id: null, sentence: told }) }))
    await screen.findByText(/^This day was scored at/)
    expect(part('Score').getByText(told)).toBeTruthy()
    expect(part('Score').queryByText(EARLIER_LEAD)).toBeNull()
  })

  it('says a score that holds no line, and shows no table for it', async () => {
    evalsScreen(anEvals({ score: aScore({ lines: [] }) }))
    await screen.findByText(/^This day was scored at/)
    expect(part('Score').getByText('The score holds no line.')).toBeTruthy()
    expect(part('Score').queryByRole('table')).toBeNull()
  })

  it('says "Not scored yet" once, for a day with no score, and offers no scorecard to open', async () => {
    evalsScreen(anEvals({ score: null }))
    await screen.findByText('Not scored yet.')
    expect(screen.getAllByText('Not scored yet.')).toHaveLength(1)
    expect(part('Score').queryByRole('button', { name: 'Open the scorecard' })).toBeNull()
  })

  it('says a day with no answer key cannot be scored, and that no key was shown', async () => {
    evalsScreen(anEvals({ score: null, has_answer_key: false }))
    expect(await screen.findByText('Not scored yet, and this day has no answer key to score it against.')).toBeTruthy()
  })

  it('opens the scorecard whole, as the scorer wrote it', async () => {
    evalsScreen(anEvals())
    await screen.findByText(/^This day was scored at/)
    fireEvent.click(part('Score').getByRole('button', { name: 'Open the scorecard' }))
    const card = await dialogNamed('The scorecard')
    expect(card.getByText(/Findings with the right state\s+4\/5/)).toBeTruthy()
  })
})
