import { act, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { WATCH_MS } from '../../api/polling'
import { aControls, SETTINGS_LEAD, wallsDown } from '../../test/controls'
import { aRealMeta } from '../../test/meta'
import { openApp } from '../../test/open'
import { cellsOf, part } from '../../test/parts'
import { answer, main, press } from '../../test/screen'
import { tick } from '../../test/time'
import { PARTS } from './settingsSentence'
import { openSettings } from './test/settingsPage'

const PARTS_IN_ORDER = ['The limits', 'People and roles', 'Days', 'The switch and the limits of a run', 'The harness']
const RIGHT_COLUMN = 'Who owns the morning'
const GUARD_WALL = /^Every call of the agents is judged before it runs\./

/** The titles of the parts in the middle column: the screen without its right column. */
const middleTitles = () => within(screen.getByRole('main')).getAllByRole('heading', { level: 2 })
  .filter((heading) => heading.closest('aside') === null)
  .map((heading) => heading.textContent)
/** The titles of the parts in the right column. */
const rightTitles = () => within(screen.getByRole('complementary', { name: RIGHT_COLUMN })).getAllByRole('heading', { level: 2 })
  .map((heading) => heading.textContent)

describe('Settings: its parts in the contract\'s order, and one sentence first', () => {
  it('has the parts under the title in the contract\'s order, and the sandbox copy last, in sandbox mode only', async () => {
    await openSettings()
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Settings')
    expect(middleTitles()).toEqual([...PARTS_IN_ORDER, 'The sandbox copy'])
    expect(rightTitles()).toEqual([RIGHT_COLUMN])
  })

  it('has no sandbox copy in real mode', async () => {
    await openSettings({}, { answers: { 'GET /api/meta': { json: aRealMeta() } } })
    await waitFor(() => expect(middleTitles()).toEqual(PARTS_IN_ORDER))
    expect(rightTitles()).toEqual([RIGHT_COLUMN])
  })

  it('is the screen of the Settings tab, and the sentence that comes first is what the agents may do and who sets the limits', async () => {
    await openSettings()
    expect(answer()).toBe(SETTINGS_LEAD)
    expect(screen.getByRole('link', { name: 'Settings' }).getAttribute('aria-current')).toBe('page')
  })

  it('reads the controls of the day the address names', async () => {
    const page = await openSettings({}, { search: '?day=best_case' })
    expect(page.server.asked()).toContain('GET /api/controls?day=best_case')
  })

  it('says one action, not "1 actions", when one is locked', async () => {
    await openSettings({ locked_actions: [{ action: 'Set a limit', hook: 'The limits belong to the desk.', deny: 'Bash(python3 -m premarket set *)' }] })
    expect(answer()).toBe('The agents draft and never act, and a person sets the limits: 1 action is locked against them.')
  })

  it('says no action is listed as locked when the list is empty, which is not "could not be read"', async () => {
    await openSettings({ locked_actions: [] })
    expect(answer()).toBe('The agents draft and never act, and a person sets the limits: no action is listed as locked against them.')
  })
})

describe('Settings: the harness, each wall as it stands now', () => {
  it('says how many walls are down in the first sentence, and each wall in its row with the server\'s own sentence', async () => {
    await openSettings({ harness: wallsDown('stop_check') })
    expect(answer()).toBe('One wall is down.')
    const down = part('The harness').getByRole('row', { name: /^A run does not end with a finding unfinished\./ })
    expect(cellsOf(down)).toEqual(['Down', 'Held by a hook.', 'The server says the stop check is not wired.'])
  })

  it('says how many walls are down when there is more than one', async () => {
    await openSettings({ harness: wallsDown('stop_check', 'connectors') })
    expect(answer()).toBe('2 walls are down.')
  })

  it('says a wall that holds in the server\'s sentence, with what it is for, on the screen as it opens', async () => {
    await openSettings({ harness: wallsDown('stop_check') })
    const holds = part('The harness').getByRole('row', { name: GUARD_WALL })
    expect(cellsOf(holds)).toEqual(['Holds', 'Held by a hook.', 'The guard hook is wired and refused a test call.'])
  })

  it('says what holds a wall in words, and says so when nothing is named', async () => {
    const [first, second, ...rest] = aControls().harness ?? []
    if (first === undefined || second === undefined) throw new Error('The fixture has walls.')
    await openSettings({ harness: [{ ...first, held_by: ['hook', 'rule', 'setting'] }, { ...second, held_by: [] }, ...rest] })
    expect(cellsOf(part('The harness').getByRole('row', { name: GUARD_WALL }))[1]).toBe('Held by a hook and a deny rule and a setting.')
    expect(cellsOf(part('The harness').getByRole('row', { name: /^A run does not end/ }))[1]).toBe('Nothing is named as holding it.')
  })

  it('draws no key of the answer for a wall, down or holding', async () => {
    await openSettings({ harness: wallsDown('stop_check') })
    expect(screen.getByRole('region', { name: 'The harness' }).textContent).not.toMatch(/[a-z]+_[a-z]+/)
  })

  it('says the walls could not be read, in the first sentence and the part, and never that no wall is down', async () => {
    await openSettings({ harness: null, problems: [{ part: 'harness', sentence: 'The settings file is not valid JSON.' }] })
    expect(answer()).toBe('The walls of the harness could not be read, so it is not known whether one is down.')
    expect(part('The harness').getByText('The settings file is not valid JSON.')).toBeTruthy()
    expect(part('The harness').queryByRole('table')).toBeNull()
  })
})

describe('Settings: a part the server could not read is named first, and is never "nothing"', () => {
  it('names a part it does not show in the first sentence, and says the server\'s sentence at the top with the part named', async () => {
    await openSettings({ locked_actions: null, problems: [{ part: 'locked_actions', sentence: 'The deny rules could not be read.' }] })
    expect(answer()).toBe('A person sets the limits; could not be read: locked actions.')
    expect(main().getByText('locked actions: The deny rules could not be read.')).toBeTruthy()
  })

  it('names each unread part in the order of the answer, each with the server\'s sentence in its place or at the top', async () => {
    await openSettings({
      roles: null,
      agents: null,
      problems: [{ part: 'roles', sentence: 'The roles file is missing.' }, { part: 'agents', sentence: 'The agents folder is missing.' }],
    })
    expect(answer()).toBe(`${SETTINGS_LEAD.replace(/: 2 actions.*$/, '')}: 2 actions are locked against them; could not be read: roles and agents.`)
    expect(part('People and roles').getByText('The roles file is missing.')).toBeTruthy()
    expect(main().getByText('agents: The agents folder is missing.')).toBeTruthy()
  })

  it('says at the top a problem about a part that was read, so that the sentence is not lost', async () => {
    await openSettings({ problems: [{ part: 'people', sentence: 'Zed Q was left out: the name rule refuses it.' }] })
    expect(main().getByText('people: Zed Q was left out: the name rule refuses it.')).toBeTruthy()
    expect(part('People and roles').queryByText('Zed Q was left out: the name rule refuses it.')).toBeNull()
  })

  it.each(PARTS)('shows the sentence of the server for %s when it could not be read', async (name) => {
    const sentence = `The server could not read ${name}.`
    await openSettings({ [name]: null, problems: [{ part: name, sentence }] })
    expect(main().getAllByText(sentence, { exact: false }).length).toBeGreaterThan(0)
  })

  it('says that a part could not be read, in words, when the server gave no sentence for it, and never leaves it blank', async () => {
    await openSettings({ limits: null })
    expect(part('The limits').getByText('This part could not be read, and the server did not say why.')).toBeTruthy()
  })
})

describe('Settings: a reading that failed, and a server that is gone', () => {
  it('says the settings did not load, with the server\'s sentence, and reads again on request', async () => {
    const unreadable = { status: 409, json: { error: { code: 'unreadable', message: 'config/thresholds.json is not valid JSON.' } } }
    let failing = true
    openApp({
      hash: '/settings',
      answers: { 'GET /api/controls': () => (failing ? unreadable : { json: aControls() }) },
    })
    expect(await screen.findByText('config/thresholds.json is not valid JSON.')).toBeTruthy()
    expect(screen.getByRole('heading', { level: 1, name: 'Settings' })).toBeTruthy()
    failing = false
    press('Try again')
    expect(await screen.findByRole('heading', { level: 2, name: 'The limits' })).toBeTruthy()
  })

  describe('with the clock in the test\'s hands', () => {
    beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
    afterEach(() => vi.useRealTimers())

    it('keeps what it read when the page loses the server, and says so', async () => {
      let polls = 0
      await openSettings({}, { answers: { 'GET /api/version': () => (++polls === 2 ? 'unreachable' : { json: { version: 'v1' } }) } })
      await act(async () => { await tick(WATCH_MS) })
      expect((await screen.findByRole('alert')).textContent).toMatch(/^This page lost the server at/)
      expect(answer()).toBe(SETTINGS_LEAD)
      expect(screen.getByRole('main').hasAttribute('data-old')).toBe(true)
    })
  })
})
