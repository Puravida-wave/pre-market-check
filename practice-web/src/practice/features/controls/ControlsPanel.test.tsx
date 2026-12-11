import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../shared/api'
import { ApiError } from '../../../shared/api/errors'
import { real } from '../../test/real'
import { ControlsPanel } from './ControlsPanel'

vi.mock('../../../shared/api', () => ({ api: { controls: vi.fn() } }))

beforeEach(() => {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) { this.setAttribute('open', '') }
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) { this.removeAttribute('open') }
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const section = (name: string) => screen.findByRole('region', { name, hidden: true })

describe('your controls', () => {
  it('is closed and asks for nothing until it is opened', () => {
    render(<ControlsPanel open={false} onClose={() => undefined} />)
    expect(api.controls).not.toHaveBeenCalled()
  })

  it('has six sections, one for each chapter that sets something, each empty until its chapter has run', async () => {
    // What the server sends before anyone has set anything: the levels, the locked actions and the owners come from the repo, the rest is empty.
    vi.mocked(api.controls).mockResolvedValue(real.controls.empty)
    render(<ControlsPanel open onClose={() => undefined} />)
    for (const name of ['Borrow limit', 'Answer key', 'Job card']) {
      expect(within(await section(name)).getByText('Not set yet.')).toBeTruthy()
    }
    expect(within(await section('Alert levels that block')).getByText('Critical')).toBeTruthy()
    expect(within(await section('Locked actions')).queryByText('Not set yet.')).toBeNull()
    expect(document.querySelectorAll('.control-n')).toHaveLength(6)
    expect(Array.from(document.querySelectorAll('.control-n')).map((n) => n.textContent)).toEqual(['1', '3', '5', '6', '7', '8'])
  })

  it('fills each section in from what has been set, the borrow limit with the time of the story', async () => {
    vi.mocked(api.controls).mockResolvedValue(real.controls.end)
    render(<ControlsPanel open onClose={() => undefined} />)
    expect(within(await section('Alert levels that block')).getByText('Error')).toBeTruthy()
    expect(within(await section('Borrow limit')).getByText('0.85, set by Ana Ruiz at 07:46.')).toBeTruthy()
    const locked = await section('Locked actions')
    expect(within(locked).getByText('Hook: Only a named person approves.')).toBeTruthy()
    expect(within(locked).getByText('Deny rule: Bash(python3 -m premarket approve *)')).toBeTruthy()
    expect(within(locked).getByText('Deny rule: None: the guard alone holds it.')).toBeTruthy()
    expect(within(await section('Owners table')).getByText('Platform Support')).toBeTruthy()
    expect(within(await section('Answer key')).getByText('Written by Ana Ruiz. The agents cannot read it.')).toBeTruthy()
    const card = await section('Job card')
    expect(within(card).getByText('Ana Ruiz')).toBeTruthy()
    expect(within(card).getAllByText('not set')).toHaveLength(2)
    expect(document.body.textContent).not.toMatch(/2026|00:\d\d:\d\dZ/)
  })

  it('says the answer key is written, without a name, when the server has none to give', async () => {
    vi.mocked(api.controls).mockResolvedValue({ ...real.controls.end, answer_key: { written: true, by: '' } })
    render(<ControlsPanel open onClose={() => undefined} />)
    expect(within(await section('Answer key')).getByText('Written. The agents cannot read it.')).toBeTruthy()
  })

  it('says it did not load, in the server\'s words, and offers to try again', async () => {
    vi.mocked(api.controls).mockRejectedValueOnce(new ApiError(503, 'unavailable', 'The controls cannot be read right now.'))
    render(<ControlsPanel open onClose={() => undefined} />)
    expect(await screen.findByText('Your controls did not load')).toBeTruthy()
    expect(screen.getByText('The controls cannot be read right now.')).toBeTruthy()
    vi.mocked(api.controls).mockResolvedValueOnce(real.controls.limit)
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(within(await section('Borrow limit')).getByText('0.85, set by Ana Ruiz at 07:46.')).toBeTruthy()
  })
})
