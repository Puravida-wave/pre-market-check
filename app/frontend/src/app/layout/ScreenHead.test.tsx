import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ScreenHead } from '../../components/ScreenHead'
import dock from '../../features/logs/dock/dock.css?raw'
import { declarationsOf } from '../../test/css'
import layout from './layout.css?raw'

/** The pixels a declaration says first: "1 1 384px" is 384, "min(100%, 420px)" is 420, "360px" is 360. */
const pixels = (value: string | undefined): number => Number(/(\d+)px/.exec(value ?? '')?.[1])

describe('the head of a screen, as its sheet places it', () => {
  it('names the block of the title and its sentence, so that the sheet can tell it from what stands beside it', () => {
    render(<ScreenHead title="Today" answer="The sentence." aside={<p>Beside it</p>} />)
    expect(screen.getByRole('heading', { level: 1, name: 'Today' }).parentElement?.classList.contains('dx-head-title')).toBe(true)
  })

  it('lets the title and its sentence give way before what stands beside them drops below: the block starts small, grows, and may shrink', () => {
    const title = declarationsOf(layout, '.dx-head-title')
    expect(title?.get('flex')).toMatch(/^1 1 \d+px$/)
    expect(title?.get('min-width')).toBe('0')
    expect(declarationsOf(layout, '.dx-head')?.get('flex-wrap')).toBe('wrap')
  })

  it('leaves the title and its sentence room to stand on one row from 1280 px wide with the sidebar open: the block starts no wider than the main area', () => {
    const window = 1280
    const main = window - pixels(declarationsOf(dock, '.dx-dock')?.get('width')) - 2 * 32
    const basis = pixels(declarationsOf(layout, '.dx-head-title')?.get('flex'))
    expect(basis).toBeGreaterThan(0)
    expect(basis).toBeLessThanOrEqual(main)
  })
})
