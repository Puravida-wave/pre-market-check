import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { RunNeeded } from './RunNeeded'

afterEach(cleanup)

const line = () => screen.getByRole('status')
const startLink = () => within(line()).getByRole('link', { name: 'Start the full run' })

describe('the line of a task that reads the full run, while there are no findings', () => {
  it('says the full run has not been started, and leads to the task that starts it', () => {
    render(<RunNeeded gap={{ kind: 'not_started' }} />)
    expect(line().textContent).toBe('The full run has not been started, so this exercise has nothing to read yet. Go to Start the full run: press Start there, or use the saved run.')
    expect(startLink().getAttribute('href')).toBe('#/1/3')
  })

  it('says the agents are working and how long they take, with nothing to press', () => {
    render(<RunNeeded gap={{ kind: 'working' }} />)
    expect(line().textContent).toBe('The agents are working now, so this exercise has nothing to read yet. They take between 2 and 15 minutes from the start.')
    expect(within(line()).queryByRole('link')).toBeNull()
  })

  it('says a start that ended without findings in the server\'s own words, with the time it was recorded, and leads to the same task', () => {
    render(<RunNeeded gap={{ kind: 'attempt', reason: 'Claude Code was not found on this machine.', at: '12:36 UTC', open: false }} />)
    expect(line().textContent).toBe('Claude Code was not found on this machine. That was recorded at 12:36 UTC. This exercise has nothing to read yet. Go to Start the full run: press Start there, or use the saved run.')
    expect(startLink().getAttribute('href')).toBe('#/1/3')
  })

  it('leaves the time out when the server gave none', () => {
    render(<RunNeeded gap={{ kind: 'attempt', reason: "The agents' last run ended without findings.", at: '', open: false }} />)
    expect(line().textContent).toBe("The agents' last run ended without findings. This exercise has nothing to read yet. Go to Start the full run: press Start there, or use the saved run.")
  })

  it('sends nobody to Start over a run that may still be working: a start that has not ended is for when nothing works on it any more', () => {
    render(<RunNeeded gap={{ kind: 'attempt', reason: 'The agent is starting, so nothing has been looked into yet.', at: '12:36 UTC', open: true }} />)
    expect(line().textContent).toBe('The agent is starting, so nothing has been looked into yet. That was recorded at 12:36 UTC. This exercise has nothing to read yet. If nothing is working on it any more, go to Start the full run: press Start there, or use the saved run.')
    expect(startLink().getAttribute('href')).toBe('#/1/3')
  })

  it('shows nothing once the findings are there', () => {
    const { container } = render(<RunNeeded gap={null} />)
    expect(container.textContent).toBe('')
    expect(screen.queryByRole('status')).toBeNull()
  })
})
