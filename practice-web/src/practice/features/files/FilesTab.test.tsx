import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../shared/api'
import { ApiError } from '../../../shared/api/errors'
import { FilesTab } from './FilesTab'

vi.mock('../../../shared/api', () => ({ api: { listFiles: vi.fn(), readFile: vi.fn(), putCell: vi.fn(), resetPractice: vi.fn(), runEngine: vi.fn() } }))

const HEADER = ['PrimeBrokerBankName', 'RequestedBorrowDollars', 'ApprovedBorrowDollars']
const borrow = (approvedMs: string) => ({
  path: 'borrow_check.csv', kind: 'csv' as const, header: HEADER,
  rows: [{ line: 2, cells: ['Goldman Sachs', '125000000', '125000000'] }, { line: 3, cells: ['Morgan Stanley', '98000000', approvedMs] }],
})

beforeEach(() => {
  vi.mocked(api.listFiles).mockResolvedValue({ files: [{ path: 'borrow_check.csv', kind: 'csv', rows: 2, columns: 3 }, { path: 'alerts_check.csv', kind: 'csv', rows: 1, columns: 1 }] })
  vi.mocked(api.readFile).mockResolvedValue(borrow('98000000'))
})
beforeEach(() => sessionStorage.clear())
afterEach(() => { cleanup(); vi.clearAllMocks() })

describe('the practice borrow data in Files', () => {
  it('lets a person clear a cell, and says what changed', async () => {
    vi.mocked(api.putCell).mockResolvedValue({ ok: true, changed: [{ path: 'borrow_check.csv', line: 3, column: 'ApprovedBorrowDollars', before: '98000000', after: '' }] })
    render(<FilesTab scenario="practice" practice target={null} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Change ApprovedBorrowDollars, line 3: 98000000' }))
    fireEvent.click(screen.getByRole('button', { name: 'Clear' }))
    expect((screen.getByRole('textbox', { name: /New value for ApprovedBorrowDollars, line 3/ }) as HTMLInputElement).value).toBe('')
    fireEvent.change(screen.getByRole('textbox', { name: 'Your name' }), { target: { value: 'Ana Ruiz' } })
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Save' })) })
    expect(api.putCell).toHaveBeenCalledWith('practice', { path: 'borrow_check.csv', line: 3, column: 'ApprovedBorrowDollars', value: '', by: 'Ana Ruiz' })
    expect(await screen.findByText(/Saved\. Line 3, ApprovedBorrowDollars: 98000000 → empty/)).toBeTruthy()
    vi.mocked(api.runEngine).mockResolvedValue({} as never)
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Run the practice day again' })) })
    expect(api.runEngine).toHaveBeenCalledWith('practice', undefined)
    expect(await screen.findByText(/What happened shows what the checks say now/)).toBeTruthy()
  })

  it('offers no run when the save changed nothing', async () => {
    vi.mocked(api.putCell).mockResolvedValue({ ok: true, changed: [] })
    render(<FilesTab scenario="practice" practice target={null} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Change ApprovedBorrowDollars, line 3: 98000000' }))
    fireEvent.change(screen.getByRole('textbox', { name: 'Your name' }), { target: { value: 'Ana Ruiz' } })
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Save' })) })
    expect(await screen.findByText(/Nothing changed/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Run the practice day again' })).toBeNull()
  })

  it('shows a long column name by its last part, with the full name on hover', async () => {
    vi.mocked(api.readFile).mockResolvedValue({ ...borrow('98000000'), header: ['PrimeBrokerBankName', 'Stats.RequestedBorrowDollars', 'Stats.ApprovedBorrowDollars'] })
    render(<FilesTab scenario="practice" practice target={null} />)
    const th = await screen.findByRole('columnheader', { name: 'ApprovedBorrowDollars' })
    expect(th.getAttribute('title')).toBe('Stats.ApprovedBorrowDollars')
  })

  it('keeps a shipped day read-only', async () => {
    render(<FilesTab scenario="sample_day" practice={false} target={null} />)
    await screen.findByRole('region', { name: /borrow_check.csv/ })
    expect(screen.queryByRole('button', { name: /^Change / })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Reset the practice morning' })).toBeNull()
  })

  it('puts the borrow data back after one question', async () => {
    vi.mocked(api.resetPractice).mockResolvedValue({ ok: true, restored: ['borrow_check.csv'] })
    render(<FilesTab scenario="practice" practice target={null} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Reset the practice morning' }))
    expect(screen.getByText(/Put the borrow data back as it came\?/)).toBeTruthy()
    fireEvent.change(screen.getByRole('textbox', { name: 'Your name' }), { target: { value: 'Ana Ruiz' } })
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Yes, reset' })) })
    expect(api.resetPractice).toHaveBeenCalledWith('practice', 'Ana Ruiz')
    await waitFor(() => expect(screen.getByText(/The borrow data is back as it came/)).toBeTruthy())
    vi.mocked(api.runEngine).mockResolvedValue({} as never)
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Run the practice day again' })) })
    expect(api.runEngine).toHaveBeenCalledWith('practice', undefined)
    expect(await screen.findByText(/What happened shows what the checks say now/)).toBeTruthy()
  })
})

describe('the name that every change in Files needs', () => {
  it('is asked for before a cell is saved, never filled in, and nothing is sent without it', async () => {
    render(<FilesTab scenario="practice" practice target={null} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Change ApprovedBorrowDollars, line 3: 98000000' }))
    expect((screen.getByRole('textbox', { name: 'Your name' }) as HTMLInputElement).value).toBe('')
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Save' })) })
    expect(screen.getByText('Type your name. A decision always needs a person.')).toBeTruthy()
    fireEvent.change(screen.getByRole('textbox', { name: 'Your name' }), { target: { value: 'Your name' } })
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Save' })) })
    expect(screen.getByText('Type your own name, not the hint.')).toBeTruthy()
    expect(api.putCell).not.toHaveBeenCalled()
  })

  it('is remembered from the last name typed, for the next change', async () => {
    vi.mocked(api.putCell).mockResolvedValue({ ok: true, changed: [] })
    vi.mocked(api.resetPractice).mockResolvedValue({ ok: true, restored: [] })
    render(<FilesTab scenario="practice" practice target={null} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Change ApprovedBorrowDollars, line 3: 98000000' }))
    fireEvent.change(screen.getByRole('textbox', { name: 'Your name' }), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    fireEvent.click(screen.getByRole('button', { name: 'Reset the practice morning' }))
    expect((screen.getByRole('textbox', { name: 'Your name' }) as HTMLInputElement).value).toBe('Ana Ruiz')
  })

  it('shows what the server says when it refuses the name, for a cell and for the reset', async () => {
    vi.mocked(api.putCell).mockRejectedValue(new ApiError(400, 'name_needed', 'Say who you are: type your own name.'))
    vi.mocked(api.resetPractice).mockRejectedValue(new ApiError(400, 'name_needed', 'Say who you are: type your own name.'))
    sessionStorage.setItem('pm-name', 'Ana Ruiz')
    render(<FilesTab scenario="practice" practice target={null} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Change ApprovedBorrowDollars, line 3: 98000000' }))
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Save' })) })
    expect((await screen.findAllByText('Say who you are: type your own name.')).length).toBeGreaterThan(0)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    fireEvent.click(screen.getByRole('button', { name: 'Reset the practice morning' }))
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Yes, reset' })) })
    expect(api.resetPractice).toHaveBeenCalledWith('practice', 'Ana Ruiz')
    expect(document.querySelector('.reset-practice [role="status"]')?.textContent).toBe('Say who you are: type your own name.')
  })
})
