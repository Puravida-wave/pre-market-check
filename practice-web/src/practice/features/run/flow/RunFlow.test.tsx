import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeRun, workflow } from '../../../test/runState'
import { buildFlowModel } from './model'
import { RunFlow } from './RunFlow'

afterEach(cleanup)

const show = (run = makeRun(), selected: number | null = null, onSelect = vi.fn()) => {
  render(<RunFlow model={buildFlowModel(run, workflow, 22)} selected={selected} onSelect={onSelect} />)
  return onSelect
}

describe('the flow on screen', () => {
  it('has Code, the agents inside the guard, and the person, in that order, with the guard named', () => {
    show()
    const lanes = Array.from(document.querySelectorAll<HTMLElement>('section.flow-lane')).map((l) => l.dataset.lane)
    expect(lanes).toEqual(['code', 'agents', 'person'])
    expect(screen.getByText(/Code · Guardrail: hooks and deny rules around steps 7 to 12/)).toBeTruthy()
    expect(document.querySelector('.flow-guard')?.getAttribute('data-lane')).toBe('agents')
  })

  it('names the steps of each lane from the steps it draws', () => {
    show()
    expect(screen.getByRole('list', { name: 'Steps 1 to 6, done by code' })).toBeTruthy()
    expect(screen.getByRole('list', { name: 'Steps 13 to 16' })).toBeTruthy()
    expect(screen.getByRole('region', { name: 'A person decides, then code rechecks and remembers' })).toBeTruthy()
  })

  it('draws the four specialists and the judge, and the lead agent as step 7 inside the guard', () => {
    show()
    const agents = within(screen.getByRole('region', { name: 'The agents, inside the guard' }))
    expect(agents.getAllByRole('button', { name: /^Hand the evidence to Claude's lead agent\. Agent · Orchestrator/ })).toHaveLength(1)
    expect(agents.getAllByRole('button', { name: /Agent · Subagent/ })).toHaveLength(4)
    expect(agents.getByRole('button', { name: /^Mark the wording\. Agent · Judge/ })).toBeTruthy()   // step 12 of the run: it opens in the timeline like any other
  })

  it('draws the approval, the hold or trade decision, the recheck and the remembering in step order, each opening its step in the timeline', () => {
    const onSelect = show()
    const person = within(screen.getByRole('region', { name: 'A person decides, then code rechecks and remembers' }))
    expect(person.getAllByRole('button').map((b) => b.getAttribute('aria-label')!.split('.')[0])).toEqual(['A person approves the words', 'A person decides hold or trade', 'Recheck with new evidence', 'Remember what was decided'])
    fireEvent.click(person.getByRole('button', { name: /^A person decides hold or trade\. Person · Execution lead/ }))
    expect(onSelect).toHaveBeenLastCalledWith(14)
    fireEvent.click(person.getByRole('button', { name: /^Remember what was decided\. Code · Memory/ }))
    expect(onSelect).toHaveBeenLastCalledWith(16)
    fireEvent.click(screen.getByRole('button', { name: /^Mark the wording\./ }))
    expect(onSelect).toHaveBeenLastCalledWith(12)
  })

  it('says who does a step, how, where it stands and what it checked, to a screen reader', () => {
    const run = makeRun()
    run.steps = run.steps.map((s) => (s.n === 3 ? { ...s, validation: { check: 'columns and row counts', ok: true, detail: '22 files' } } : s))
    show(run)
    expect(screen.getByRole('button', { name: 'Load the files. Code · Validation. Done. Method: typed schema. 22 files. Passed: columns and row counts. 22 files.' })).toBeTruthy()
    expect(screen.getByText('✓ columns and row counts')).toBeTruthy()
  })

  it('opens the step in the timeline when a node is pressed, and every specialist is step 8', () => {
    const onSelect = show()
    fireEvent.click(screen.getByRole('button', { name: /^Run the checks\./ }))
    expect(onSelect).toHaveBeenLastCalledWith(4)
    fireEvent.click(screen.getAllByRole('button', { name: /Agent · Subagent/ })[2]!)
    expect(onSelect).toHaveBeenLastCalledWith(8)
  })

  it('marks the selected step on every node of it', () => {
    show(makeRun(), 8)
    expect(document.querySelectorAll('.flow-node[data-selected]')).toHaveLength(4)
  })

  it('says new evidence goes back to step 2, the context, and not to load', () => {
    show()
    expect(screen.getByText('New evidence goes back to step 2, the context. At a later time the phases change.')).toBeTruthy()
    expect(document.body.textContent).not.toContain('load.inputs')
  })

  it('shows the recheck as not started until a person has decided, with the key of the three colours', () => {
    show(makeRun((n) => (n < 13 ? 'done' : n === 13 ? 'waiting' : 'done')))
    expect(screen.getByRole('button', { name: /^Recheck with new evidence\. Code · Re-run\. Not started/ })).toBeTruthy()
    const key = screen.getByLabelText('Key to the canvas')
    expect(within(key).getAllByText(/^(Code|Agents|Person)$/)).toHaveLength(3)
  })

  it('labels the numbers: flagged items, checks by state, and findings pending when there are none', () => {
    show(makeRun(undefined, { findings: null, drafts: [] }))
    expect(screen.getByText(/^flagged items:/)).toBeTruthy()
    expect(screen.getByLabelText('Checks by state')).toBeTruthy()
    expect(screen.getByText(/findings pending/)).toBeTruthy()
  })
})
