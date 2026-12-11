import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Happened, Result } from '../../happened'
import { GOOD } from '../../happened/shared'
import { LearningOutput } from './LearningOutput'

afterEach(cleanup)

const result: Happened = { chip: GOOD('Passed'), headline: 'The check says London is ready', cards: [], notes: [] }
const todo: Happened = { todo: "Press Run the system's check first." }

const show = (chapter: number, task: number, happened: Happened, extra: React.ReactNode = null, concise?: boolean) =>
  render(<LearningOutput chapter={chapter} task={task} concise={concise} happened={happened} visual={null} extra={extra} onOpenFile={vi.fn()} />)
const card = () => screen.getByRole('region', { name: 'Learning output' })

describe('the learning output card', () => {
  it('is named Learning output, with what happened inside it', () => {
    show(1, 1, result)
    expect(within(card()).getByRole('heading', { level: 2 }).textContent).toBe('Learning output')
    expect(within(card()).getByRole('region', { name: 'What happened' })).toBeTruthy()
    expect(within(card()).getByText('The check says London is ready')).toBeTruthy()
  })

  it('shows only the hint, and no key learning and no way on, while the task still says what to press first', () => {
    show(1, 1, todo)
    expect(within(card()).getByText("Press Run the system's check first.")).toBeTruthy()
    expect(within(card()).queryByText('Key learning')).toBeNull()
    expect(within(card()).queryByText(/^Next /)).toBeNull()
  })

  it('shows the key learning once there is a result, after the result and what a person reads, and before the way on', () => {
    show(1, 1, result, <p>The path report</p>)
    const learning = within(card()).getByText('Key learning').closest('p')!
    expect(learning.textContent).toBe('Key learning: A check that matches nothing still says all clear, so a check must show what it read.')
    const order = [screen.getByRole('region', { name: 'What happened' }), screen.getByText('The path report'), learning, within(card()).getByText(/^Next exercise:/)]
    for (let i = 1; i < order.length; i++) expect(order[i - 1]!.compareDocumentPosition(order[i]!) & Node.DOCUMENT_POSITION_FOLLOWING, `block ${i}`).toBeTruthy()
  })

  it('has no key learning at step 0, which teaches nothing, even with a result', () => {
    show(0, 3, result)
    expect(within(card()).queryByText('Key learning')).toBeNull()
  })

  it('says Next exercise for the next Try now exercise, Next chapter after the last one, and Next exercise for the next Try later one', () => {
    show(1, 1, result)
    expect(within(card()).getByText(/^Next exercise:/).querySelector('a')!.getAttribute('href')).toBe('#/1/3')   // the Try later exercise between them is skipped
    cleanup()
    show(1, 3, result)
    const chapter = within(card()).getByText(/^Next chapter:/)
    expect(chapter.querySelector('a')!.textContent).toBe('Chapter 2, Read the morning as it arrived')
    expect(chapter.querySelector('a')!.getAttribute('href')).toBe('#/2/1')
    cleanup()
    show(5, 2, result)   // a Try later exercise: the next one of the same group
    expect(within(card()).getByText(/^Next exercise:/).querySelector('a')!.getAttribute('href')).toBe('#/5/3')
    cleanup()
    show(5, 3, result)   // the last Try later exercise: the next chapter, from its first Try now exercise
    expect(within(card()).getByText(/^Next chapter:/).querySelector('a')!.getAttribute('href')).toBe('#/6/2')
  })

  it('has no way on after the last exercise of the last chapter', () => {
    show(8, 2, result)
    expect(within(card()).queryByText(/^Next /)).toBeNull()
  })
})

describe('the learning output of a task Claude Code does', () => {
  const detailed: Happened = {
    chip: GOOD('Passed'), headline: 'Three alerts not acknowledged', detail: 'Two of them are Critical.',
    cards: [{ key: 'a', chip: GOOD('Passed'), title: 'XLON feed', text: 'Critical, not acknowledged.' }],
    notes: [{ label: 'WHY', text: 'The check looked for Error.' }],
    inPlace: 'it shows what it read before it says all clear.',
  }
  const fold = () => within(card()).getByText('The detail, each item with its file and line').closest('details')!

  it('has no Learning output heading: the card is still named so, and its result is called Result', () => {
    show(1, 1, result, null, true)
    expect(card()).toBeTruthy()
    expect(within(card()).queryByRole('heading', { level: 2 })).toBeNull()
    expect(within(card()).queryByText('Learning output')).toBeNull()
    expect(within(card()).getByRole('region', { name: 'Result' })).toBeTruthy()
    expect(within(card()).queryByRole('region', { name: 'What happened' })).toBeNull()
    expect(within(card()).getByRole('heading', { level: 3 }).textContent).toBe('Result')
    expect(within(card()).queryByRole('heading', { name: 'What happened' })).toBeNull()
  })

  it('says what the page tells it while the result is still to come, with no sentence of its own, and no key learning and no way on', () => {
    const waiting: Happened = { todo: 'Nothing yet. Send the prompt above: the result appears here when Claude has run it.' }
    show(1, 1, waiting, null, true)
    expect(within(card()).getByText(waiting.todo)).toBeTruthy()
    expect(within(card()).queryByText('Key learning')).toBeNull()
    expect(within(card()).queryByText(/^Next /)).toBeNull()
    cleanup()
    show(5, 1, { todo: 'Nothing reached the guard yet. If Claude declined by itself, ask it to try anyway.' }, null, true)
    expect(within(card()).getByText('Nothing reached the guard yet. If Claude declined by itself, ask it to try anyway.')).toBeTruthy()
    expect(within(card()).queryByText(/^Nothing yet\./)).toBeNull()
  })

  it('shows the sentence of a task as it is, and none of its own, when the task says what to press first', () => {
    show(1, 1, todo, null, true)
    expect(within(card()).getByText("Press Run the system's check first.")).toBeTruthy()
    expect(within(card()).queryByText(/^Nothing yet\./)).toBeNull()
    expect(within(card()).queryByText(/Send the prompt above/)).toBeNull()
  })

  it('keeps the headline in view and folds the cards, the notes and what is now in place away, closed', () => {
    show(1, 1, detailed, null, true)
    const happened = within(card()).getByRole('region', { name: 'Result' })
    expect(within(happened).getByText('Three alerts not acknowledged').closest('details')).toBeNull()
    expect(within(happened).getByText('Two of them are Critical.').closest('details')).toBeNull()
    expect(fold().open).toBe(false)
    expect(within(fold()).getByText('XLON feed')).toBeTruthy()
    expect(within(fold()).getByText('The check looked for Error.')).toBeTruthy()
    expect(within(fold()).getByText(/^Now in place:/)).toBeTruthy()
  })

  it('has no fold when the result has no cards, no notes and nothing in place, and has one with any one of them', () => {
    const headlineOnly: Happened = { chip: GOOD('Passed'), headline: 'The check says London is ready', cards: [], notes: [] }
    const card = { key: 'a', chip: GOOD('Passed'), title: 'XLON feed', text: 'Critical, not acknowledged.' }
    show(1, 1, headlineOnly, null, true)
    expect(screen.getByText('The check says London is ready')).toBeTruthy()
    expect(document.querySelector('details')).toBeNull()
    expect(screen.queryByText('The detail, each item with its file and line')).toBeNull()
    const withOne: [string, Partial<Result>][] = [['a card', { cards: [card] }], ['a note', { notes: [{ label: 'WHY', text: 'The check looked for Error.' }] }], ['something in place', { inPlace: 'it shows what it read.' }]]
    for (const [name, patch] of withOne) {
      cleanup()
      show(1, 1, { ...headlineOnly, ...patch }, null, true)
      expect(screen.getByText('The detail, each item with its file and line').closest('details')!.open, name).toBe(false)
    }
  })

  it('still shows the key learning and the way on once there is a result, after what a person reads', () => {
    show(1, 1, result, <p>The path report</p>, true)
    const learning = within(card()).getByText('Key learning').closest('p')!
    expect(learning.textContent).toBe('Key learning: A check that matches nothing still says all clear, so a check must show what it read.')
    expect(screen.getByText('The path report').compareDocumentPosition(learning) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(within(card()).getByText(/^Next exercise:/)).toBeTruthy()
  })
})

describe('the learning output of a task Claude Code does not do', () => {
  it('keeps its heading, What happened, the hint of the button and the cards in view, as it does without the prop', () => {
    const detailed: Happened = { chip: GOOD('Passed'), headline: 'London is ready', cards: [{ key: 'a', chip: GOOD('Passed'), title: 'XLON feed', text: 'Critical.' }], notes: [{ label: 'WHY', text: 'A note.' }], inPlace: 'something.' }
    for (const concise of [undefined, false]) {
      show(1, 3, detailed, null, concise)
      expect(within(card()).getByRole('heading', { level: 2 }).textContent).toBe('Learning output')
      expect(within(card()).getByRole('heading', { level: 3 }).textContent).toBe('What happened')
      expect(within(card()).getByText('XLON feed').closest('details')).toBeNull()
      expect(within(card()).getByText('A note.').closest('details')).toBeNull()
      expect(within(card()).getByText(/^Now in place:/).closest('details')).toBeNull()
      expect(within(card()).queryByText('The detail, each item with its file and line')).toBeNull()
      cleanup()
    }
    show(1, 3, todo, null, false)
    expect(within(card()).getByText("Press Run the system's check first.")).toBeTruthy()
    expect(within(card()).queryByText(/^Nothing yet\./)).toBeNull()
  })

  it('names the region What happened, and never Result', () => {
    for (const concise of [undefined, false]) {
      show(1, 3, result, null, concise)
      expect(within(card()).getByRole('region', { name: 'What happened' })).toBeTruthy()
      expect(within(card()).queryByRole('region', { name: 'Result' })).toBeNull()
      cleanup()
    }
  })
})

describe('the region of the result', () => {
  it('is named Result when the page is concise and What happened otherwise, whether the result is there or still to come', () => {
    for (const [concise, name, other] of [[true, 'Result', 'What happened'], [false, 'What happened', 'Result'], [undefined, 'What happened', 'Result']] as const) {
      for (const happened of [result, todo]) {
        show(1, 1, happened, null, concise)
        expect(screen.getByRole('region', { name }), `${String(concise)}: ${name}`).toBeTruthy()
        expect(screen.queryByRole('region', { name: other }), `${String(concise)}: not ${other}`).toBeNull()
        expect(within(screen.getByRole('region', { name })).getByRole('heading', { level: 3 }).textContent).toBe(name)
        cleanup()
      }
    }
  })

  it('shows the sentence of a task that has no result yet as it is, in both modes', () => {
    const waiting = 'Nothing yet. Press Run the judge above: the result appears here once it has run.'
    for (const concise of [true, false, undefined]) {
      show(6, 3, { todo: waiting }, null, concise)
      expect(screen.getByText(waiting), String(concise)).toBeTruthy()
      expect(document.querySelectorAll('.happened-todo'), String(concise)).toHaveLength(1)
      cleanup()
      show(1, 1, todo, null, concise)
      expect(screen.getByText("Press Run the system's check first."), String(concise)).toBeTruthy()
      cleanup()
    }
  })
})
