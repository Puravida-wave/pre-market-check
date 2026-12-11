import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { part } from '../../test/parts'
import { main } from '../../test/screen'
import { openSettings } from './test/settingsPage'

const CARD = 'Who owns the morning'
const UNREAD = 'agent.json is not valid JSON.'

/** Each line of the card: its label and what it says, as a person reads them. */
const linesOf = (): string[][] => part(CARD).getAllByRole('term').map((term) => [term.textContent ?? '', term.nextElementSibling?.textContent ?? ''])

// docs/dashboard/contract.md, Settings: "In the right column, **Who owns the morning**: the job card's owner, deputy, the time it must be ready by
// and what happens if it is late, from `job_card` of `GET /controls`, read only, a blank shown as "not set"."
describe('Settings: who owns the morning, from the job card', () => {
  it('stands in the right column, and nowhere in the middle', async () => {
    await openSettings()
    const right = within(screen.getByRole('complementary', { name: CARD }))
    expect(right.getByRole('region', { name: CARD })).toBeTruthy()
    expect(screen.getAllByRole('region', { name: CARD })).toHaveLength(1)
  })

  it('shows the owner, the deputy, the time it must be ready by and what happens if it is late, as sent, and a blank as "not set"', async () => {
    await openSettings({ job_card: { owner: 'Ana Ruiz', deputy: '', ready_by: '07:30', if_late: 'Platform Support is called.' } })
    expect(linesOf()).toEqual([['Owner', 'Ana Ruiz'], ['Deputy', 'not set'], ['Ready by', '07:30'], ['If late', 'Platform Support is called.']])
  })

  it('is read only: nothing in it can be pressed or typed in', async () => {
    await openSettings({ job_card: { owner: '', deputy: '', ready_by: '', if_late: '' } })
    expect(linesOf().map(([, said]) => said)).toEqual(['not set', 'not set', 'not set', 'not set'])
    expect([...part(CARD).queryAllByRole('button'), ...part(CARD).queryAllByRole('textbox')]).toEqual([])
  })

  it('says in the server\'s sentence, in its place and once, that the card could not be read, and never that a line is not set', async () => {
    await openSettings({ job_card: null, problems: [{ part: 'job_card', sentence: UNREAD }] })
    expect(part(CARD).getByText(UNREAD)).toBeTruthy()
    expect(main().getAllByText(UNREAD)).toHaveLength(1)
    expect(part(CARD).queryByText('not set')).toBeNull()
  })
})
