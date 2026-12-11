import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { PipelineStep } from '../api/pipeline'
import { someSteps } from '../test/runSteps'
import { StepOutputDialog } from './StepOutputDialog'

const step = (n: number): PipelineStep => {
  const found = someSteps().find((one) => one.n === n)
  if (found === undefined) throw new Error(`the test run has no step ${n}`)
  return found
}

const opened = (one: PipelineStep, onClose = vi.fn()) => {
  render(<StepOutputDialog step={one} onClose={onClose} />)
  return within(screen.getByRole('dialog', { name: `Step ${one.n}: ${one.name}` }))
}

describe('the output of one step, in a dialog that both Run and the Run steps panel open', () => {
  it('says who does the step and where it stands in the desk\'s own words, never the server\'s raw word', () => {
    const waiting = opened(step(13))
    expect(waiting.getByText('Person')).toBeTruthy()
    expect(waiting.getByText('Waiting for a person')).toBeTruthy()
    expect(waiting.queryByText('waiting')).toBeNull()
  })

  it('says what the step found and its own words, as the server gave them', () => {
    const found = opened(step(8))
    expect(found.getByText('21 open items went to 4 investigators.')).toBeTruthy()
    expect(found.getByText('Read-only. Every fact with its row, guesses labelled.')).toBeTruthy()
  })

  it('says the check made on the step and whether it held, when the server gave one', () => {
    opened({ ...step(1), validation: { check: 'The run record is saved', ok: true, detail: 'Run practice is saved.' } })
    expect(screen.getByText('Checked:')).toBeTruthy()
    expect(screen.getByText(/The run record is saved/)).toBeTruthy()
  })

  it('says what workflow.json writes for production and for what stops without it, and says when it writes nothing', () => {
    const written = opened(step(13))
    expect(written.getByText('The desk approval step in the tool they already use.')).toBeTruthy()
    expect(written.getByText('Nobody will let it near anything outward.')).toBeTruthy()
    cleanup()
    expect(opened(step(15)).getAllByText('Not written in workflow.json.')).toHaveLength(2)
  })

  it('leaves the closing to the caller: Escape asks it to close, and a step of null shows no dialog', () => {
    const onClose = vi.fn()
    opened(step(1), onClose)
    fireEvent(screen.getByRole('dialog'), new Event('cancel', { cancelable: true }))
    expect(onClose).toHaveBeenCalledTimes(1)
    cleanup()
    render(<StepOutputDialog step={null} onClose={onClose} />)
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})
