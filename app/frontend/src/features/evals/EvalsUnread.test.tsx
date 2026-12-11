import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { evalsScreen } from './test/evalsScreen'
import { screenWords } from '../../test/parts'
import { anEvals } from './test/answers'

describe('Evals: a part the server could not read is never "has not run"', () => {
  it('says the path check has not run only when the server said nothing about it', async () => {
    evalsScreen(anEvals({ path: null, judge: null }))
    expect(await screen.findByText('The path check has not run for this day.')).toBeTruthy()
    expect(screen.getByText('The AI grader has not marked this day.')).toBeTruthy()
  })

  it("gives the server's sentence for a path check and a judge file it could not read, and not \"has not run\"", async () => {
    evalsScreen(
      anEvals({
        path: null,
        judge: null,
        problems: [
          { part: 'path', sentence: 'runs/practice/path.json is not valid JSON.' },
          { part: 'judge', sentence: 'runs/practice/judge.json is not valid JSON.' },
        ],
      }),
    )
    expect(await screen.findByText('runs/practice/path.json is not valid JSON.')).toBeTruthy()
    expect(screen.getByText('runs/practice/judge.json is not valid JSON.')).toBeTruthy()
    expect(screenWords()).not.toContain('has not run for this day')
    expect(screenWords()).not.toContain('has not marked this day')
  })

  it('says the score could not be read, in the first sentence and the part, and not "Not scored yet"', async () => {
    evalsScreen(anEvals({ score: null, problems: [{ part: 'score', sentence: 'runs/practice/score.json is not valid JSON.' }] }))
    expect(await screen.findByText('The score could not be read, so it is not known whether this day was scored.')).toBeTruthy()
    const score = within(screen.getByRole('region', { name: 'Score' }))
    expect(score.getByText('runs/practice/score.json is not valid JSON.')).toBeTruthy()
    expect(score.queryByText(/Not scored yet/)).toBeNull()
  })

  it('names the part that could not be read, in words, and marks it as read-failed rather than empty', async () => {
    evalsScreen(anEvals({ path: null, problems: [{ part: 'path', sentence: 'runs/practice/path.json is not valid JSON.' }] }))
    const group = await screen.findByRole('group', { name: 'path could not be read' })
    expect(within(group).getByText('Could not be read.')).toBeTruthy()
    expect(within(group).getByText('runs/practice/path.json is not valid JSON.')).toBeTruthy()
  })

  it('tells a path check that could not be read apart from a judge that has not run, side by side', async () => {
    evalsScreen(anEvals({ path: null, judge: null, problems: [{ part: 'path', sentence: 'runs/practice/path.json is not valid JSON.' }] }))
    expect(await screen.findByText('runs/practice/path.json is not valid JSON.')).toBeTruthy()
    expect(screen.getByText('The AI grader has not marked this day.')).toBeTruthy()
    expect(screenWords()).not.toContain('The path check has not run for this day.')
  })
})
