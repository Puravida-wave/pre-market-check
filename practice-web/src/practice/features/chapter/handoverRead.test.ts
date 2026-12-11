import { beforeEach, describe, expect, it, vi } from 'vitest'

const request = vi.hoisted(() => vi.fn())
vi.mock('../../../shared/api/http', () => ({ createHttp: () => ({ request, token: async () => '' }) }))

import { readHandoverNote } from './handoverRead'

beforeEach(() => request.mockReset())

describe('reading the handover note', () => {
  it('asks the server for the note with a read, which writes nothing', async () => {
    request.mockResolvedValue({ ok: true, written: true, text: '# Handover\n\nEngineering adds a deputy.\n', path: 'runs/handover.md' })
    expect(await readHandoverNote()).toEqual({ ok: true, text: '# Handover\n\nEngineering adds a deputy.\n', path: 'runs/handover.md' })
    expect(request).toHaveBeenCalledTimes(1)
    expect(request.mock.calls[0]!.slice(0, 2)).toEqual(['GET', '/api/handover'])
  })

  it('gives nothing while no note is written, or when the answer is not a note', async () => {
    request.mockResolvedValue({ ok: true, written: false, text: null, path: 'runs/handover.md' })
    expect(await readHandoverNote()).toBeNull()
    request.mockResolvedValue({ ok: true, written: true, text: 7, path: 'runs/handover.md' })
    expect(await readHandoverNote()).toBeNull()
    request.mockResolvedValue({})
    expect(await readHandoverNote()).toBeNull()
  })

  it('names the note when the server does not', async () => {
    request.mockResolvedValue({ written: true, text: 'x' })
    expect((await readHandoverNote())!.path).toBe('runs/handover.md')
  })
})
