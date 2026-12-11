import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aMorning } from '../../../test/morning'
import { dialogNamed } from '../../../test/parts'
import { checks, openCell, withBoard } from '../test/checksPage'

const FILE = { path: 'alerts_check.csv', kind: 'csv', header: ['Alert', 'Status'], rows: [{ line: 2, cells: ['XLON_MD_Primary', 'Critical'] }] }

/** The EU alert's result, opened over a server that also gives the file the row is in. */
async function alertResult() {
  const page = checks({ ...withBoard(), 'GET /api/days/practice/file': { json: FILE } })
  await openCell('London', /XLON_MD_Primary, Critical, 07:42/)
  const result = await dialogNamed('Admiral alerts · EU')
  return { page, result, item: within(await result.findByRole('article', { name: '5:XLON_MD_Primary' })) }
}

describe('the rows an item rests on, in a result, open the file at that line', () => {
  it('names each row as a button of the file viewer, "Open alerts_check.csv at line 2", in the item\'s own words', async () => {
    const { item } = await alertResult()
    const open = item.getByRole('button', { name: 'Open alerts_check.csv at line 2' })
    expect(open.textContent).toBe('alerts_check.csv · line 2')
  })

  it('opens that file of the day at that line, and closes the result first: nothing opens inside what opened', async () => {
    const { page, item } = await alertResult()
    fireEvent.click(item.getByRole('button', { name: 'Open alerts_check.csv at line 2' }))
    expect(await screen.findByRole('heading', { name: 'alerts_check.csv, line 2' })).toBeTruthy()
    await waitFor(() => expect(document.querySelectorAll('dialog[open]')).toHaveLength(1))
    expect(page.server.asked()).toContain('GET /api/days/practice/file?path=alerts_check.csv')
  })

  it('says none cited, and offers no button, for an item that rests on no row', async () => {
    const morning = aMorning()
    morning.morning.items = morning.morning.items.map((one) => (one.item_id === '5:XLON_MD_Primary' ? { ...one, sources: [] } : one))
    checks(withBoard(undefined, morning))
    await openCell('London', /XLON_MD_Primary, Critical, 07:42/)
    const item = within(await (await dialogNamed('Admiral alerts · EU')).findByRole('article', { name: '5:XLON_MD_Primary' }))
    expect(item.getByText('Rows: none cited')).toBeTruthy()
    expect(item.queryByRole('button', { name: /^Open .* at line/ })).toBeNull()
  })
})
