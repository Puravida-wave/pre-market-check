import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../shared/api'
import { SourceDrawer } from './SourceDrawer'

vi.mock('../../../shared/api', () => ({ api: { listFiles: vi.fn(), readFile: vi.fn(), putCell: vi.fn() } }))

const csv = (path: string) => ({ path, kind: 'csv' as const, header: ['Broker', 'ApprovedBorrowDollars'], rows: [{ line: 2, cells: ['Barclays', '15M'] }, { line: 3, cells: ['UBS', ''] }] })

beforeEach(() => {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) { this.setAttribute('open', '') }
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) { this.removeAttribute('open') }
  vi.mocked(api.listFiles).mockResolvedValue({ files: [{ path: 'borrow_check.csv', kind: 'csv', rows: 2, columns: 2 }, { path: 'alerts_check.csv', kind: 'csv', rows: 2, columns: 2 }] })
  vi.mocked(api.readFile).mockImplementation(async (_scenario, path) => csv(path))
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const show = (target: { file: string; line: number | null } | null, onOpenInFiles = vi.fn(), onClose = vi.fn()) => {
  render(<SourceDrawer scenario="practice" target={target} onClose={onClose} onOpenInFiles={onOpenInFiles} />)
  return { onOpenInFiles, onClose }
}
const drawer = () => screen.findByRole('dialog', { hidden: true })

describe('the source drawer', () => {
  it('is closed and reads nothing without a citation', () => {
    show(null)
    expect(document.querySelector('dialog')?.hasAttribute('open')).toBe(false)
    expect(api.listFiles).not.toHaveBeenCalled()
  })

  it('opens the cited file beside the page, at the line, with the row marked and every column named', async () => {
    show({ file: 'alerts_check.csv', line: 3 })
    const side = await drawer()
    expect(side.className).toContain('side')
    expect(within(side).getByRole('heading', { name: 'alerts_check.csv, line 3' })).toBeTruthy()
    const table = await within(side).findByRole('table', { hidden: true })
    expect(within(table).getAllByRole('columnheader', { hidden: true }).slice(1).map((h) => h.getAttribute('title'))).toEqual(['Broker', 'ApprovedBorrowDollars'])
    expect(table.querySelector('tr[data-hit]')?.getAttribute('data-line')).toBe('3')
    expect(api.readFile).toHaveBeenCalledWith('practice', 'alerts_check.csv')
  })

  it('finds the file whichever way the citation wrote its path', async () => {
    show({ file: 'inputs/practice/alerts_check.csv', line: 2 })
    await within(await drawer()).findByRole('table', { hidden: true })
    expect(api.readFile).toHaveBeenCalledWith('practice', 'alerts_check.csv')
  })

  it('is read only, even for the borrow data, and sends a person to Files to change a cell', async () => {
    const { onOpenInFiles } = show({ file: 'borrow_check.csv', line: 3 })
    const side = await drawer()
    const table = await within(side).findByRole('table', { hidden: true })
    expect(within(table).queryAllByRole('button', { hidden: true })).toHaveLength(0)   // no cell can be clicked to change
    expect(table.getAttribute('data-editable')).toBeNull()
    fireEvent.click(within(side).getByRole('button', { name: 'Open in Files', hidden: true }))
    expect(onOpenInFiles).toHaveBeenCalledWith({ file: 'borrow_check.csv', line: 3 })
  })

  it('does not offer Files for a file nobody can change', async () => {
    show({ file: 'alerts_check.csv', line: 2 })
    await within(await drawer()).findByRole('table', { hidden: true })
    expect(screen.queryByRole('button', { name: 'Open in Files', hidden: true })).toBeNull()
  })

  it('says so when the file is not one of the day\'s files', async () => {
    show({ file: 'notes.txt', line: 1 })
    expect(await within(await drawer()).findByText(/is not an input file of this morning/)).toBeTruthy()
    expect(api.readFile).not.toHaveBeenCalled()
  })

  it('shows an error that can be tried again when the files cannot be listed', async () => {
    vi.mocked(api.listFiles).mockRejectedValueOnce(new Error('The server is not there.'))
    show({ file: 'alerts_check.csv', line: 2 })
    expect(await within(await drawer()).findByRole('alert', { hidden: true })).toBeTruthy()
    await waitFor(() => expect(api.listFiles).toHaveBeenCalledTimes(1))
  })

  it('closes with its button', async () => {
    const { onClose } = show({ file: 'alerts_check.csv', line: 2 })
    fireEvent.click(within(await drawer()).getByRole('button', { name: 'Close', hidden: true }))
    expect(onClose).toHaveBeenCalled()
  })
})
