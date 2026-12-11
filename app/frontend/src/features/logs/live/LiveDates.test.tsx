import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { LiveLine } from '../../../api/live'
import { aLive, aLiveLine } from '../../../test/live'
import { log, openLive, waitForLog } from './test/livePage'

const TUESDAY = 'Tuesday 8 December 2026'
const FRIDAY = 'Friday 11 December 2026'

/** A line of the log that says its words at this moment: the day of the guard's calls, or today's. */
const at = (id: string, when: string | null, text = `Line ${id}.`): LiveLine => aLiveLine({ id, at: when, text })

/** What the log says, top to bottom: the date rows and the words of the lines, as a person reads them. */
const reading = () => [...screen.getByRole('log', { name: 'Live log' }).querySelectorAll('.dx-live-date, .dx-live-text')].map((one) => one.textContent)

const serving = (lines: LiveLine[]) => openLive({ live: aLive({ lines }) })

describe('the date of the lines, said in the stream wherever it changes', () => {
  it('says the date in the page\'s own date words before the first line, and the lines keep their time as HH:MM:SS', async () => {
    serving([at('a', '2026-12-08T12:25:03Z')])
    await waitForLog()
    expect(reading()).toEqual([TUESDAY, 'Line a.'])
    expect(log().getByText('12:25:03')).toBeTruthy()
  })

  it('says a new date where the date changes, and not between lines of one date: old lines are not taken for what happens now', async () => {
    serving([
      at('a', '2026-12-08T12:25:03Z'),
      at('b', '2026-12-08T12:27:40Z'),
      at('c', '2026-12-11T10:55:00Z'),
      at('d', '2026-12-11T10:56:10Z'),
    ])
    await waitForLog()
    expect(reading()).toEqual([TUESDAY, 'Line a.', 'Line b.', FRIDAY, 'Line c.', 'Line d.'])
  })

  it('says the date of the UTC day the time is of, as the time is: a line just after midnight is of the new day', async () => {
    serving([at('a', '2026-12-08T23:59:59Z'), at('b', '2026-12-09T00:00:01Z')])
    await waitForLog()
    expect(reading()).toEqual([TUESDAY, 'Line a.', 'Wednesday 9 December 2026', 'Line b.'])
  })
})

describe('a line that has no time', () => {
  it('belongs to no date: it neither starts a date nor ends the one above it', async () => {
    serving([
      at('a', '2026-12-08T12:25:03Z'),
      at('b', null),
      at('c', '2026-12-08T12:27:40Z'),
      at('d', null),
      at('e', '2026-12-11T10:55:00Z'),
    ])
    await waitForLog()
    expect(reading()).toEqual([TUESDAY, 'Line a.', 'Line b.', 'Line c.', 'Line d.', FRIDAY, 'Line e.'])
  })

  it('stands above the first date when the stream starts with it: the date is said at the first line that has one', async () => {
    serving([at('a', null), at('b', '2026-12-08T12:25:03Z')])
    await waitForLog()
    expect(reading()).toEqual(['Line a.', TUESDAY, 'Line b.'])
  })

  it('leaves the stream with no date row when no line has a time, and still says the time was not recorded', async () => {
    serving([at('a', null), at('b', null)])
    await waitForLog()
    expect(reading()).toEqual(['Line a.', 'Line b.'])
    expect(log().getAllByText('not recorded')).toHaveLength(2)
  })
})
