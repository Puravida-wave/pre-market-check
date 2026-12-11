import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../../shared/api'
import { ApiError } from '../../../../shared/api/errors'
import { deskStore } from '../../../state/desk'
import { real } from '../../../test/real'
import { DeskForm } from './DeskForm'

vi.mock('../../../../shared/api', () => ({ api: { putDesk: vi.fn(), desk: vi.fn() } }))

// The roles and the people are what the server sent: the desk before anyone has said who they are, and the desk after Step 0.
const desk = real.desk.saved
const onSaved = vi.fn()

beforeEach(() => {
  sessionStorage.clear()
  deskStore.set({ desk: real.desk.empty, me: null })
  vi.mocked(api.putDesk).mockResolvedValue(desk)
  vi.mocked(api.desk).mockResolvedValue(real.desk.empty)
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const type = (label: RegExp | string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
const press = async () => { await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Save who I am' })) }) }

describe('you and your desk', () => {
  it('offers the roles of the desk the server sends, and the question about coding, with nothing filled in', () => {
    render(<DeskForm onSaved={onSaved} />)
    expect((screen.getByLabelText('Your name') as HTMLInputElement).value).toBe('')
    expect(Array.from((screen.getByLabelText('Your role') as HTMLSelectElement).options).map((o) => o.textContent)).toEqual(['Choose', 'AOMC analyst', 'Execution trader', 'Engineer'])
    expect(screen.getByRole('radio', { name: 'Yes' })).toBeTruthy()
    expect(screen.getByRole('radio', { name: 'No' })).toBeTruthy()
  })

  it('asks for each answer before it saves, and sends nothing until all three are there', async () => {
    render(<DeskForm onSaved={onSaved} />)
    await press()
    expect(screen.getByRole('alert').textContent).toBe('Type your name. A decision always needs a person.')
    type('Your name', 'Ana Ruiz')
    await press()
    expect(screen.getByRole('alert').textContent).toBe('Choose your role.')
    type('Your role', 'aomc_analyst')
    await press()
    expect(screen.getByRole('alert').textContent).toBe('Say whether you code.')
    expect(api.putDesk).not.toHaveBeenCalled()
  })

  it('records the person under their own name, keeps who they are for the rest of the app, and says so', async () => {
    render(<DeskForm onSaved={onSaved} />)
    type('Your name', 'Ana Ruiz')
    type('Your role', 'aomc_analyst')
    fireEvent.click(screen.getByRole('radio', { name: 'No' }))
    await press()
    expect(api.putDesk).toHaveBeenCalledWith({ name: 'Ana Ruiz', role: 'aomc_analyst', codes: false, by: 'Ana Ruiz' })
    expect(screen.getByRole('status').textContent).toBe('Saved. You are Ana Ruiz, AOMC analyst.')
    expect(deskStore.get().me).toMatchObject({ name: 'Ana Ruiz', role: 'aomc_analyst', story_at: '07:45' })
    expect(sessionStorage.getItem('pm-name')).toBe('Ana Ruiz')   // the other forms start with it
  })

  it('tells the page to read the job card again once the desk is saved, and not when it is not', async () => {
    render(<DeskForm onSaved={onSaved} />)
    await press()
    expect(onSaved).not.toHaveBeenCalled()
    type('Your name', 'Ana Ruiz')
    type('Your role', 'aomc_analyst')
    fireEvent.click(screen.getByRole('radio', { name: 'No' }))
    await press()
    expect(onSaved).toHaveBeenCalledTimes(1)
  })

  it('shows what the server says when it refuses', async () => {
    vi.mocked(api.putDesk).mockRejectedValue(new ApiError(400, 'name_needed', 'Say who you are: type your own name.'))
    render(<DeskForm onSaved={onSaved} />)
    type('Your name', 'Ana Ruiz')
    type('Your role', 'engineer')
    fireEvent.click(screen.getByRole('radio', { name: 'Yes' }))
    await press()
    expect(screen.getByRole('status').textContent).toBe('Say who you are: type your own name.')
    expect(deskStore.get().me).toBeNull()
  })

  it('has no roles of its own: when the server has sent none it asks again, and says so when it still has none', async () => {
    deskStore.set({ desk: null, me: null })
    vi.mocked(api.desk).mockRejectedValue(new ApiError(503, 'unavailable', 'The desk cannot be read right now.'))
    render(<DeskForm onSaved={onSaved} />)
    expect(Array.from((screen.getByLabelText('Your role') as HTMLSelectElement).options).map((o) => o.textContent)).toEqual(['Choose'])
    expect(await screen.findByText('The roles of the desk did not load: The desk cannot be read right now.')).toBeTruthy()
    expect(api.desk).toHaveBeenCalledTimes(1)
  })

  it('takes the roles from the server when they were not there yet', async () => {
    deskStore.set({ desk: null, me: null })
    render(<DeskForm onSaved={onSaved} />)
    await act(async () => undefined)
    expect(Array.from((screen.getByLabelText('Your role') as HTMLSelectElement).options).map((o) => o.textContent)).toEqual(['Choose', 'AOMC analyst', 'Execution trader', 'Engineer'])
  })

  it('shows the sentence of the server when the role is refused later: the desk\'s words for a role that may not decide', async () => {
    vi.mocked(api.putDesk).mockRejectedValue(new ApiError(400, 'bad_desk', 'That role is not one of the desk\'s roles.'))
    render(<DeskForm onSaved={onSaved} />)
    type('Your name', 'Ana Ruiz')
    type('Your role', 'engineer')
    fireEvent.click(screen.getByRole('radio', { name: 'No' }))
    await press()
    expect(screen.getByRole('status').textContent).toBe('That role is not one of the desk\'s roles.')
  })

  it('saves your own role only: it sends the name typed as the one who saves, and shows the server\'s sentence when it says it is not yours', async () => {
    // The server's own refusal, as it sent it when a role was saved for somebody else.
    const { code, message: sentence } = real.errors.onlyYourOwnRole
    expect(code).toBe('only_your_own_role')
    vi.mocked(api.putDesk).mockRejectedValue(new ApiError(403, code, sentence))
    render(<DeskForm onSaved={onSaved} />)
    type('Your name', '  Ana Ruiz ')
    type('Your role', 'aomc_analyst')
    fireEvent.click(screen.getByRole('radio', { name: 'Yes' }))
    await press()
    const body = vi.mocked(api.putDesk).mock.calls[0]![0]
    expect(body.by).toBe(body.name)
    expect(body.by).toBe('Ana Ruiz')
    expect(screen.getByRole('status').textContent).toBe(sentence)
    expect(deskStore.get().me).toBeNull()
  })
})
