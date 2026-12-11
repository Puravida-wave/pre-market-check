import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../shared/api'
import { reloadRun } from '../../state/live'
import { runPracticeDay } from './practiceRun'

vi.mock('../../../shared/api', () => ({ api: { runEngine: vi.fn() } }))
vi.mock('../../state/live', () => ({ reloadRun: vi.fn(async () => undefined) }))

afterEach(() => vi.clearAllMocks())

describe('running the checks on a day from a button', () => {
  it('runs the engine, then waits for the screens to hold the new run', async () => {
    const order: string[] = []
    vi.mocked(api.runEngine).mockImplementation(async () => { order.push('engine'); return { ok: true, lines: [] } })
    vi.mocked(reloadRun).mockImplementation(async () => { order.push('reload') })
    await runPracticeDay('practice')
    expect(order).toEqual(['engine', 'reload'])
    expect(api.runEngine).toHaveBeenCalledWith('practice', undefined)
  })

  it('runs at a clock when one is given', async () => {
    vi.mocked(api.runEngine).mockResolvedValue({ ok: true, lines: [] })
    await runPracticeDay('practice', '14:15')
    expect(api.runEngine).toHaveBeenCalledWith('practice', '14:15')
  })

  it('does nothing when a run of the day is going: the one going is the one that counts', async () => {
    let finish: () => void = () => undefined
    vi.mocked(api.runEngine).mockImplementation(() => new Promise((ok) => { finish = () => ok({ ok: true, lines: [] }) }))
    const first = runPracticeDay('practice')
    await runPracticeDay('practice')
    expect(api.runEngine).toHaveBeenCalledTimes(1)
    finish()
    await first
    // once it has ended, the next press runs again
    vi.mocked(api.runEngine).mockResolvedValue({ ok: true, lines: [] })
    await runPracticeDay('practice')
    expect(api.runEngine).toHaveBeenCalledTimes(2)
  })

  it('lets another day run at the same time, and frees the day when a run fails', async () => {
    vi.mocked(api.runEngine).mockRejectedValueOnce(new Error('no'))
    await expect(runPracticeDay('held_out')).rejects.toThrow('no')
    vi.mocked(api.runEngine).mockResolvedValue({ ok: true, lines: [] })
    await runPracticeDay('held_out')
    expect(api.runEngine).toHaveBeenCalledTimes(2)
  })
})
