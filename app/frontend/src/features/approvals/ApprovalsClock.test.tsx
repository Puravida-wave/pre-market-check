import { screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { WATCH_MS } from '../../api/polling'
import { LOST_SERVER } from '../../lib/decisionWords'
import { ANA } from '../../test/meta'
import { aMorning } from '../../test/morning'
import { iAmThe } from '../../test/people'
import { answer } from '../../test/screen'
import { LATE_MS, tick } from '../../test/time'
import { approvals, draftCard, SAID } from './test/approvalsPage'

describe('To decide: what the clock decides, on a clock the test moves', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says it is reading, and then starts with the sentence the tab and Today are counted from', async () => {
    approvals({ 'GET /api/morning': { json: aMorning(), delayMs: LATE_MS } })
    expect(await screen.findByText('Reading What waits for you.')).toBeTruthy()
    expect(screen.queryByText(SAID)).toBeNull()
    await tick(LATE_MS)
    await screen.findByText(SAID)
    expect(answer()).toBe(SAID)
    expect(screen.getByRole('link', { name: /^To decide/ }).getAttribute('aria-current')).toBe('page')
  })

  it('turns every decision off, with the reason, when the page has lost the server', async () => {
    const state = { lost: false }
    approvals({ 'GET /api/version': () => (state.lost ? 'unreachable' : { json: { version: 'v1' } }) })
    await iAmThe(ANA)
    const card = await draftCard('Platform Support')
    expect(card.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).not.toBe('true')
    state.lost = true
    await tick(WATCH_MS)
    expect((await screen.findByRole('alert')).textContent).toMatch(/^This page lost the server at \d\d:\d\d:\d\d\. What you see is from then\.$/)
    const approve = card.getByRole('button', { name: 'Approve' })
    expect(approve.getAttribute('aria-disabled')).toBe('true')
    expect(approve.title).toBe(LOST_SERVER)
    expect(card.getByRole('button', { name: 'Reject with a reason' }).getAttribute('aria-disabled')).toBe('true')
  })
})
