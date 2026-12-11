import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { anOverview } from '../test/answers'
import { ClockPart } from './ClockPart'

const overview = anOverview()
const clock = () => overview.clock ?? (() => { throw new Error('The practice overview has a clock.') })()

const drawn = (patch: Partial<NonNullable<typeof overview.clock>> = {}, problems = overview.problems) => render(
  <ClockPart clock={{ ...clock(), ...patch }} regions={overview.regions} problems={problems} />,
)

const lane = (region: string) => within(screen.getByRole('listitem', { name: `${region} on the clock` }))

/** The EU lane of the practice clock, as the server sent it: each place is the server's minutes from the first open. */
const eu = () => clock().lanes[0] ?? (() => { throw new Error('The practice clock has an EU lane.') })()

describe('today on each market\'s clock', () => {
  it('is a part headed by its title, which says the times are UTC and that each region is judged on its own session', () => {
    drawn()
    const part = within(screen.getByRole('region', { name: "Today on each market's clock" }))
    expect(part.getByText("UTC · each region is judged on its own session, never another's")).toBeTruthy()
  })

  it('says what the day spans, now and the time the data is as of, in the server\'s times', () => {
    drawn()
    expect(screen.getByText('From 00:00 to 21:00')).toBeTruthy()
    expect(screen.getByText('Now 07:45')).toBeTruthy()
    expect(screen.getByText('Data read as of 07:45')).toBeTruthy()
    expect(screen.getByText('A capture the checks wait for')).toBeTruthy()
  })

  it('has one lane for each region, in the server\'s order, each with the markets of the region and where they stand', () => {
    drawn()
    expect(screen.getAllByRole('listitem').map((one) => one.getAttribute('aria-label'))).toEqual(['EU on the clock', 'US on the clock', 'APAC on the clock'])
    expect(lane('EU').getByText('London Not ready')).toBeTruthy()
    expect(lane('EU').getByText('Xetra Ready with exceptions')).toBeTruthy()
    expect(lane('APAC').getByText('Tokyo Closed')).toBeTruthy()
  })

  it('says each lane in words as well: the sessions from open to close, and each capture with the time from which its market is due', () => {
    drawn()
    expect(lane('EU').getByText('XLON open 08:00 to 16:30 · XLON capture 07:42, due from 07:00')).toBeTruthy()
    expect(lane('APAC').getByText('XTKS open 00:00 to 06:30')).toBeTruthy()
  })

  it('says a region with no session and no capture has none, and draws nothing for it', () => {
    drawn({ lanes: [{ region: 'EU', sessions: [], captures: [] }] })
    expect(lane('EU').getByText('No session today.')).toBeTruthy()
  })

  it('gives each market the clock report\'s word and the server\'s sentence, in the lane of the market it is about', () => {
    drawn()
    const us = lane('US')
    expect(us.getByText('Clock differs')).toBeTruthy()
    expect(us.getByText(/trading_hours\.csv line 4 says 13:30 UTC\./)).toBeTruthy()
    expect(lane('APAC').getByText('Clock not checked')).toBeTruthy()
    expect(lane('EU').getByText('Clock matches')).toBeTruthy()
    expect(lane('EU').queryByText('Clock differs')).toBeNull()
  })

  it('draws no report when the market clocks could not be made, and says why in the server\'s sentence', () => {
    drawn({ markets: null, unzoned: null, unzoned_total: 0 }, [{ part: 'clock', sentence: 'config/markets.json could not be read.' }])
    expect(screen.queryByText(/^Clock /)).toBeNull()
    expect(screen.getByText('config/markets.json could not be read.')).toBeTruthy()
  })

  it('lists the times that have no time zone, with the server\'s count, and places none of them on a lane', () => {
    drawn()
    expect(screen.getByText('1 time with no time zone')).toBeTruthy()
    expect(screen.getByRole('cell', { name: 'manual_trades.csv' })).toBeTruthy()
    expect(screen.getByRole('cell', { name: '07:31' })).toBeTruthy()
  })

  it('says nothing about times with no zone when the server found none', () => {
    drawn({ unzoned: [], unzoned_total: 0 })
    expect(screen.queryByText(/with no time zone/)).toBeNull()
  })

  it('labels the grid with the server\'s own hours', () => {
    const { container } = drawn()
    const hours = [...container.querySelectorAll('.dx-hours text')].map((label) => label.textContent)
    expect(hours).toEqual(['00:00', '03:00', '06:00', '09:00', '12:00', '15:00', '18:00', '21:00'])
  })

  it('draws each session from its open to its close, and now and the time the data is as of, at the server\'s own moments', () => {
    const { container } = drawn()
    const chart = container.querySelector('[aria-label="EU on the clock"] svg')
    const line = (name: string) => chart?.querySelector(`.dx-chart-${name}`)
    const [session, capture] = [eu().sessions[0], eu().captures[0]]
    expect([line('session')?.getAttribute('x1'), line('session')?.getAttribute('x2')]).toEqual([String(session?.open_minute), String(session?.close_minute)])
    expect(line('now')?.getAttribute('x1')).toBe(String(clock().now_minute))
    expect(line('as-of')?.getAttribute('x1')).toBe(String(clock().as_of_minute))
    expect(line('capture')?.getAttribute('x1')).toBe(String(capture?.at_minute))
    expect([line('due')?.getAttribute('x1'), line('due')?.getAttribute('x2')]).toEqual([String(capture?.due_minute), String(capture?.at_minute)])
  })

  it('draws each thing at the place the server sent, and works out no place of its own from a time', () => {
    const { container } = drawn({
      now_minute: 470,
      lanes: [{
        region: 'EU',
        sessions: [{ mic: 'XLON', open_utc: '2026-11-04T08:00:00Z', close_utc: '2026-11-04T16:30:00Z', open_minute: 481, close_minute: 991 }],
        captures: [],
      }],
    })
    const chart = container.querySelector('[aria-label="EU on the clock"] svg')
    const session = chart?.querySelector('.dx-chart-session')
    expect([session?.getAttribute('x1'), session?.getAttribute('x2')]).toEqual(['481', '991'])
    expect(chart?.querySelector('.dx-chart-now')?.getAttribute('x1')).toBe('470')
  })

  it('draws in minutes from the day\'s start, never in milliseconds since 1970, which a browser cannot place', () => {
    const { container } = drawn()
    expect(container.querySelector('[aria-label="EU on the clock"] svg')?.getAttribute('viewBox')).toBe('0 0 1440 10')
    expect(container.querySelector('.dx-hours svg')?.getAttribute('viewBox')).toBe('0 0 1440 45')
    expect(container.querySelector('.dx-hours text')?.getAttribute('x')).toBe(String(clock().hours[0]?.minute))
  })

  it('says a moment the server did not give is not recorded, and draws no mark for it', () => {
    const { container } = drawn({ from: null, to: null, now: null, as_of: null, now_minute: null, as_of_minute: null })
    expect(screen.getByText('From not recorded to not recorded')).toBeTruthy()
    expect(screen.getByText('Now not recorded')).toBeTruthy()
    expect(screen.getByText('Data read as of not recorded')).toBeTruthy()
    expect(container.querySelector('.dx-chart-now')).toBeNull()
    expect(container.querySelector('.dx-chart-as-of')).toBeNull()
    expect(container.querySelector('.dx-lane-chart')).toBeNull()
  })

  it('lists the times with no time zone without a count when the server gave none', () => {
    drawn({ unzoned_total: null })
    expect(screen.getByText('Times with no time zone')).toBeTruthy()
    expect(screen.getByRole('cell', { name: 'manual_trades.csv' })).toBeTruthy()
  })

  it('draws no window for a capture the server gave no start for, and nothing for a moment the server could not place', () => {
    const { container } = drawn({
      lanes: [{
        region: 'EU',
        sessions: [],
        captures: [
          { mic: 'XLON', at: '2026-11-04T07:42:00Z', due_from: null, at_minute: 462, due_minute: null },
          { mic: 'XETR', at: 'not a time', due_from: '2026-11-04T07:00:00Z', at_minute: null, due_minute: 420 },
        ],
      }],
    })
    expect(container.querySelector('.dx-chart-due')).toBeNull()
    expect([...container.querySelectorAll('.dx-chart-capture')].map((mark) => mark.getAttribute('x1'))).toEqual(['462'])
  })
})
