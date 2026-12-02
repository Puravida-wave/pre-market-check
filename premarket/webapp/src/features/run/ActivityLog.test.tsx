import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { activityStore } from '../../state/live'
import { real } from '../../test/real'
import { ActivityLog } from './ActivityLog'

afterEach(() => cleanup())

const put = (events = real.activity.events) => act(() => activityStore.set({ events, status: 'ready', error: null }))

describe('the activity log line', () => {
  it('counts the calls that were blocked and the times the stop check held a run, apart, from what the server sent', () => {
    put()
    const { container } = render(<ActivityLog />)
    const chips = [...container.querySelectorAll('summary .chip')].map((c) => c.textContent)
    const blocked = real.activity.events.filter((e) => e.blocked && e.actor !== 'stop check').length
    expect(chips).toEqual([`${blocked} blocked`, '3 held'])
  })

  it('says nothing of either when nothing was stopped', () => {
    put(real.activity.events.filter((e) => !e.blocked))
    const { container } = render(<ActivityLog />)
    expect(container.querySelectorAll('summary .chip')).toHaveLength(0)
  })
})
