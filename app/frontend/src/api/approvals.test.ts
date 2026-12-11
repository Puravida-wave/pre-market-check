import { describe, expect, it } from 'vitest'
import { aMorning, aMorningWithNoRun } from '../test/morning'
import { approvalsWaiting, decideRows, unread, waitsWords } from './approvals'

const unreadMorning = () => aMorning({ decide: null, problems: [{ part: 'decide', sentence: 'The draft folder could not be read.' }] })

describe('what waits for a person, said once for the tab, Today and To decide', () => {
  it('counts the server\'s own list of what waits, drafts and explanations, and says it in one sentence', () => {
    expect(approvalsWaiting(aMorning())).toEqual({ count: 3, sentence: 'Waiting for you: 2 drafts to decide, 1 explanation to confirm.' })
  })

  it('says only what waits: a draft alone, an explanation alone', () => {
    const drafts = aMorning({ morning: { ...aMorning().morning, waiting: { drafts: ['Broker.md'], explanations: [] } } })
    const explanations = aMorning({ morning: { ...aMorning().morning, waiting: { drafts: [], explanations: ['10:ENG-001'] } } })
    expect(approvalsWaiting(drafts).sentence).toBe('Waiting for you: 1 draft to decide.')
    expect(approvalsWaiting(explanations).sentence).toBe('Waiting for you: 1 explanation to confirm.')
  })

  it('says nothing waits when the lists are empty, and counts 0', () => {
    const none = aMorning({ morning: { ...aMorning().morning, waiting: { drafts: [], explanations: [] } } })
    expect(approvalsWaiting(none)).toEqual({ count: 0, sentence: 'Nothing waits for you.' })
  })

  it('says there is no run for a day without one, and counts 0', () => {
    expect(approvalsWaiting(aMorningWithNoRun())).toEqual({ count: 0, sentence: 'Nothing waits for you: there is no run for this day.' })
  })

  it('has no count while the morning is read', () => {
    expect(approvalsWaiting(undefined)).toEqual({ count: null, sentence: 'What waits for you is being read.' })
  })

  it('still counts what the list says waits when the text of the drafts could not be read, and says so: never as nothing', () => {
    expect(approvalsWaiting(unreadMorning())).toEqual({
      count: 3,
      sentence: 'Waiting for you: 2 drafts to decide, 1 explanation to confirm, and the text of 3 items could not be read.',
    })
  })
})

describe('the rows a decision needs', () => {
  it('splits the rows of `decide` by the server\'s list of what waits', () => {
    const rows = decideRows(aMorning())
    expect(rows?.waiting.drafts.map((draft) => draft.name)).toEqual(['Platform Support.md', 'Broker.md'])
    expect(rows?.decided.drafts.map((draft) => draft.name)).toEqual(['ATI.md'])
    expect(rows?.waiting.explanations.map((one) => one.item_id)).toEqual(['10:ENG-001'])
  })

  it('has no rows when what a decision needs could not be read: that is not the same as a day with nothing to decide', () => {
    expect(decideRows(unreadMorning())).toBeNull()
  })

  it('names everything that waits as unread when `decide` is null, and only the names with no row otherwise', () => {
    expect(unread(unreadMorning())).toEqual(['Platform Support.md', 'Broker.md', '10:ENG-001'])
    expect(unread(aMorning())).toEqual([])
    const missing = aMorning({ decide: { drafts: aMorning().decide?.drafts.filter((draft) => draft.name !== 'Broker.md') ?? [], explanations: [] } })
    expect(unread(missing)).toEqual(['Broker.md', '10:ENG-001'])
  })

  it('words what waits', () => {
    expect(waitsWords(aMorning())).toBe('2 drafts to decide, 1 explanation to confirm')
  })
})
