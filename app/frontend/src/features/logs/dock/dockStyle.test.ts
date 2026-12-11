import { describe, expect, it } from 'vitest'
import layout from '../../../app/layout/layout.css?raw'
import { declarationsOf } from '../../../test/css'
import dock from './dock.css?raw'

describe('the Logs sidebar, as its sheet places it', () => {
  const side = declarationsOf(dock, '.dx-dock')

  it('sticks under the bar while the page scrolls, and is as tall as the window under the bar', () => {
    expect(side?.get('position')).toBe('sticky')
    expect(side?.get('top')).toBe('var(--bar-height)')
    expect(side?.get('height')).toBe('calc(100vh - var(--bar-height))')
  })

  it('ends where the Terminal begins when the Terminal is open: its height, 420 and no more than 70% of the window, is taken off', () => {
    expect(declarationsOf(dock, '.dx-dock[data-terminal]')?.get('height')).toBe('calc(100vh - var(--bar-height) - min(420px, 70vh))')
  })

  it('is a column that holds the live log and the link under it, and cuts what the live log does not scroll itself', () => {
    expect(side?.get('display')).toBe('flex')
    expect(side?.get('flex-direction')).toBe('column')
    expect(side?.get('overflow')).toBe('hidden')
  })

  it('is a rail while it is collapsed, narrower than when it is open', () => {
    expect(side?.get('width')).toBe('360px')
    expect(declarationsOf(dock, '.dx-dock[data-open="false"]')?.get('width')).toBe('52px')
  })

  it('docks at the right edge of the window: the frame gives the page the room that is left and the sidebar its own column', () => {
    const frame = declarationsOf(layout, '.dx-frame')
    expect(frame?.get('display')).toBe('grid')
    expect(frame?.get('grid-template-columns')).toBe('minmax(0, 1fr) auto')
    expect(frame?.get('align-items')).toBe('start')
  })

  it('never reaches past the window: the sidebar is at most as wide as the window', () => {
    expect(side?.get('max-width')).toBe('100vw')
  })
})
