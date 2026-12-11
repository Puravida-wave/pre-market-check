import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../shared/api'
import { reloadRun } from '../../state/live'
import { sessionStore } from '../../state/session'
import { keepHandover, perform, loadSavedRun } from './actions'
import { readHandoverNote } from './handoverRead'

vi.mock('../../../shared/api', () => ({ api: { runEngine: vi.fn(), recheck: vi.fn(), startAgent: vi.fn(), runCite: vi.fn(), score: vi.fn(), runPath: vi.fn(), runJudge: vi.fn(), writeHandover: vi.fn(), ready: vi.fn(), loadSavedRun: vi.fn() } }))
vi.mock('../../state/live', () => ({ reloadRun: vi.fn(async () => undefined) }))
vi.mock('./handoverRead', () => ({ readHandoverNote: vi.fn() }))

beforeEach(() => {
  sessionStore.set({ handover: null, ready: null })
  for (const call of Object.values(api)) vi.mocked(call as () => Promise<unknown>).mockResolvedValue({ ok: true })
})
afterEach(() => vi.clearAllMocks())

describe('what the buttons of a task do', () => {
  it('runs the checks, then reads the run: at the day clock, or at the time the task names', async () => {
    await perform({ kind: 'engine', label: 'Load' }, 'practice')
    expect(api.runEngine).toHaveBeenLastCalledWith('practice', undefined)
    await perform({ kind: 'engine', label: 'x', at: '07:45' }, 'practice')
    expect(api.runEngine).toHaveBeenLastCalledWith('practice', '07:45')
    expect(reloadRun).toHaveBeenCalledWith('practice')
  })

  it('rechecks at a time, then reads the run', async () => {
    await perform({ kind: 'recheck', label: 'Run at 14:15', at: '14:15' }, 'practice')
    expect(api.recheck).toHaveBeenCalledWith('practice', '14:15')
    expect(reloadRun).toHaveBeenCalledWith('practice')
  })

  it('starts the agent, runs the number check, scores, checks the path and runs the judge, each on the day', async () => {
    await perform({ kind: 'start', label: 'Start' }, 'practice')
    await perform({ kind: 'cite', label: 'x' }, 'practice')
    await perform({ kind: 'score', label: 'x' }, 'practice')
    await perform({ kind: 'path', label: 'x' }, 'practice')
    await perform({ kind: 'judge', label: 'x' }, 'practice')
    for (const call of [api.startAgent, api.runCite, api.score, api.runPath, api.runJudge]) expect(call).toHaveBeenCalledWith('practice')
    expect(reloadRun).toHaveBeenCalledTimes(5)
  })

  it('keeps the handover it wrote', async () => {
    vi.mocked(api.writeHandover).mockResolvedValue({ ok: true, text: '# Handover', path: 'runs/handover.md' })
    await perform({ kind: 'handover', label: 'Write the handover' }, 'practice')
    expect(sessionStore.get().handover).toEqual({ ok: true, text: '# Handover', path: 'runs/handover.md' })
  })

  it('keeps what the check of this machine said, asks it fresh, and reads no run', async () => {
    const ready = { checks: [{ key: 'python3', ok: true, level: 'ok' as const, text: 'Python 3.11.' }], summary: 'READY | python3 ok' }
    vi.mocked(api.ready).mockResolvedValue(ready)
    await perform({ kind: 'ready', label: 'Check' }, 'practice')
    expect(api.ready).toHaveBeenCalledWith(true)
    expect(sessionStore.get().ready).toEqual(ready)
    expect(reloadRun).not.toHaveBeenCalled()
  })

  it('loads the saved run and reads the run again: what the number check and the path check say of it is in the run', async () => {
    vi.mocked(api.loadSavedRun).mockResolvedValue(undefined)
    await loadSavedRun('practice')
    expect(api.loadSavedRun).toHaveBeenCalledWith('practice')
    expect(reloadRun).toHaveBeenCalledWith('practice')
  })

  it('reads nothing again when the saved run cannot be loaded', async () => {
    vi.mocked(api.loadSavedRun).mockRejectedValue(new Error('refused'))
    await expect(loadSavedRun('practice')).rejects.toThrow('refused')
    expect(reloadRun).not.toHaveBeenCalled()
  })

  it('lets the error out, so the button can say it in one sentence, and reads nothing', async () => {
    vi.mocked(api.runCite).mockRejectedValue(new Error('no findings'))
    await expect(perform({ kind: 'cite', label: 'x' }, 'practice')).rejects.toThrow('no findings')
    expect(reloadRun).not.toHaveBeenCalled()
  })
})

describe('the handover note a call wrote', () => {
  it('keeps the note that is on disk for the page, by reading it and never by writing it', async () => {
    const note = { ok: true, text: '# Handover\n', path: 'runs/handover.md' }
    vi.mocked(readHandoverNote).mockResolvedValue(note)
    await keepHandover()
    expect(sessionStore.get().handover).toEqual(note)
    expect(api.writeHandover).not.toHaveBeenCalled()
  })

  it('keeps nothing while no note is written, and what the page held stays', async () => {
    vi.mocked(readHandoverNote).mockResolvedValue(null)
    await keepHandover()
    expect(sessionStore.get().handover).toBeNull()
    const held = { ok: true, text: 'Earlier note.', path: 'runs/handover.md' }
    sessionStore.patch({ handover: held })
    await keepHandover()
    expect(sessionStore.get().handover).toEqual(held)
  })
})
