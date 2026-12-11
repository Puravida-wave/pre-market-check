import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ClaudeWatch } from './watch'

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

const setup = (text = '') => {
  const watch = new ClaudeWatch()
  const screen = { text }
  watch.follow(() => screen.text)
  return { watch, screen }
}

describe('how Claude Code is doing', () => {
  it('starts as starting, and reads the screen once after the output has settled', () => {
    const { watch, screen } = setup()
    expect(watch.status.get()).toBe('starting')
    screen.text = 'Claude Code v2.1.98\n? for shortcuts'
    watch.output()
    watch.output()
    vi.advanceTimersByTime(249)
    expect(watch.status.get()).toBe('starting')
    vi.advanceTimersByTime(1)
    expect(watch.status.get()).toBe('ready')
  })

  it('follows the screen: not signed in, a question, and ready again', () => {
    const { watch, screen } = setup()
    for (const [text, expected] of [['Not logged in · Run /login\n? for shortcuts', 'login'], ['Yes, I trust this folder', 'question'], ['? for shortcuts', 'ready']] as const) {
      screen.text = text
      watch.output()
      vi.advanceTimersByTime(250)
      expect(watch.status.get()).toBe(expected)
    }
  })

  it('takes a screen it does not know as ready once the output has stopped, and never before it has printed', () => {
    const { watch, screen } = setup()
    vi.advanceTimersByTime(10000)
    expect(watch.status.get()).toBe('starting')
    screen.text = 'a screen from a newer Claude Code'
    watch.output()
    vi.advanceTimersByTime(1999)
    expect(watch.status.get()).toBe('starting')
    vi.advanceTimersByTime(1)
    expect(watch.status.get()).toBe('ready')
  })

  it('does not take an empty screen for ready', () => {
    const { watch } = setup('   \n')
    watch.output()
    vi.advanceTimersByTime(5000)
    expect(watch.status.get()).toBe('starting')
  })

  it('says stopped when it has ended, and missing when there is nothing to run, and starts over on reset', () => {
    const { watch, screen } = setup()
    watch.ended()
    expect(watch.status.get()).toBe('stopped')
    screen.text = '? for shortcuts'
    watch.output()
    vi.advanceTimersByTime(5000)
    expect(watch.status.get()).toBe('stopped')   // nothing is read once it has ended
    watch.reset()
    expect(watch.status.get()).toBe('starting')
    watch.missing()
    expect(watch.status.get()).toBe('missing')
  })

  it('stops every timer when the page closes, and keeps what it found', () => {
    const { watch, screen } = setup()
    screen.text = '? for shortcuts'
    watch.output()
    watch.stop()
    vi.advanceTimersByTime(10000)
    expect(watch.status.get()).toBe('starting')
  })
})
