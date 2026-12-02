import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { event } from '../../test/practiceFixtures'
import { useKeepHandover } from './useHandover'

const keep = vi.hoisted(() => vi.fn(async () => undefined))
vi.mock('./actions', () => ({ keepHandover: keep }))

afterEach(() => {
  cleanup()
  keep.mockClear()
})

function Page({ events }: { events: ReturnType<typeof event>[] }) {
  useKeepHandover(events)
  return null
}

const claude = (seq: number) => event(seq, 'ran python3 -m premarket handover', { kind: 'command' })
const button = (seq: number) => event(seq, 'wrote the handover note (runs/handover.md)', { kind: 'command', source: 'engine', actor: 'engine' })

describe('keeping the handover note for the page', () => {
  it('reads nothing while no call of the exercise wrote it', () => {
    render(<Page events={[event(1, 'ran python3 -m premarket run practice', { kind: 'command' }), event(2, 'read runs/handover.md', { kind: 'read' })]} />)
    expect(keep).not.toHaveBeenCalled()
  })

  it('reads the note once a call of Claude, or of the button, wrote it, and again for each later call', () => {
    const view = render(<Page events={[claude(1)]} />)
    expect(keep).toHaveBeenCalledTimes(1)
    view.rerender(<Page events={[claude(1), event(2, 'read runs/handover.md', { kind: 'read' })]} />)
    expect(keep).toHaveBeenCalledTimes(1)   // a call that wrote nothing is no reason to read it again
    view.rerender(<Page events={[claude(1), button(3)]} />)
    expect(keep).toHaveBeenCalledTimes(2)
  })

  it('does not let a note that cannot be read break the page', () => {
    keep.mockRejectedValueOnce(new Error('down'))
    expect(() => render(<Page events={[claude(1)]} />)).not.toThrow()
  })
})
