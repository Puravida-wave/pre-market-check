import { describe, expect, it } from 'vitest'
import whoMark from '../../../components/whoMark.css?raw'
import { AA, ratio, tokenColour } from '../../../test/contrast'
import { declarationsOf } from '../../../test/css'
import facts from './LineFacts.tsx?raw'
import live from './live.css?raw'

/** What a sheet declares for a selector, or the failure that says the sheet has no such rule: a test never reads a value it guessed. */
function rule(selector: string, sheet = live): Map<string, string> {
  const declared = declarationsOf(sheet, selector)
  if (declared === undefined) throw new Error(`There is no rule ${selector}.`)
  return declared
}

/** The value a rule gives a property, or the failure that says it gives none. */
function value(selector: string, property: string, sheet = live): string {
  const found = rule(selector, sheet).get(property)
  if (found === undefined) throw new Error(`${selector} sets no ${property}.`)
  return found
}

/** The ratio of light to dark of the colour a rule paints its text with, over a ground (a token) or over the ground the rule itself paints. */
const contrast = (selector: string, ground: string, sheet = live) => ratio(tokenColour(value(selector, 'color', sheet)), tokenColour(ground))

const LINES = value('.dx-live-log', 'background')
const PANEL = 'var(--panel)'

describe('the live log fills the room it is given and scrolls its lines in a box of their own', () => {
  it('is a column that takes the height its parent gives, and may be shorter than its lines', () => {
    const column = rule('.dx-live')
    expect(column.get('display')).toBe('flex')
    expect(column.get('flex-direction')).toBe('column')
    expect(column.get('flex')).toBe('1 1 0')
    expect(column.get('min-height')).toBe('0')
  })

  it('scrolls the lines on its own, keeps the scroll from the page, and keeps the reader\'s place when lines come in or go out', () => {
    const box = rule('.dx-live-log')
    expect(box.get('overflow-y')).toBe('auto')
    expect(box.get('overscroll-behavior')).toBe('contain')
    expect(box.get('overflow-anchor')).toBe('auto')
    expect(box.get('min-height')).toBe('0')
    expect(box.get('flex')).toBe('1 1 0')
  })
})

describe('the panel of a line, on a screen that does not load the Logs screen', () => {
  it('has the styles of the Logs screen\'s panel: its own file imports the sheet, for Today does not load the Logs screen', () => {
    expect(facts).toMatch(/import '\.\.\/logs\.css'/)
  })
})

describe('the lines, as a terminal draws them', () => {
  it('sets the words of a line, its time and the seconds of a run in a monospace face', () => {
    expect(value('.dx-live-text', 'font')).toContain('var(--font-mono)')
    expect(value('.dx-live-time', 'font')).toContain('var(--font-mono)')
    expect(value('.dx-live-seconds', 'font')).toContain('var(--font-mono)')
  })

  it('keeps a line inside its column: a long path or word breaks, it is not clipped, and the line keeps its own breaks', () => {
    expect(value('.dx-live-text', 'overflow-wrap')).toBe('anywhere')
    expect(value('.dx-live-text', 'white-space')).toBe('pre-wrap')
  })

  it('draws the words that open something as plain words over the width: no box of a button', () => {
    const pick = rule('.dx-live-pick')
    expect(pick.get('display')).toBe('block')
    expect(pick.get('width')).toBe('100%')
    expect(pick.get('text-align')).toBe('left')
    expect(pick.get('background')).toBe('transparent')
    expect(pick.get('border')).toBe('none')
  })
})

describe('every word reads at 4.5 to 1 or better on the ground it stands on', () => {
  it('reads on the ground of the strip of what runs', () => {
    for (const selector of ['.dx-live-eyebrow', '.dx-live-title', '.dx-live-where', '.dx-live-meta']) {
      expect(contrast(selector, PANEL), selector).toBeGreaterThanOrEqual(AA)
    }
  })

  it('reads on the ground of the lines: the date, the time, the name, the title of a process, the note of lines let go, and the words of a line', () => {
    for (const selector of ['.dx-live-date', '.dx-live-time', '.dx-live-name', '.dx-live-process', '.dx-live-note', '.dx-live-text']) {
      expect(contrast(selector, LINES), selector).toBeGreaterThanOrEqual(AA)
    }
    expect(contrast('.dx-live-line[data-tone="failed"] .dx-live-text, .dx-live-line[data-tone="blocked"] .dx-live-text', LINES)).toBeGreaterThanOrEqual(AA)
  })

  it('reads in the chip of a source, in the word of a tone, and in the mark of who did it, whatever shade the chip is', () => {
    const chips = ['.dx-live-chip, .dx-live-tone', '.dx-live-chip[data-tone="allowed"], .dx-live-tone[data-tone="done"]']
    const refused = '.dx-live-chip[data-tone="blocked"], .dx-live-tone[data-tone="blocked"], .dx-live-tone[data-tone="failed"]'
    for (const selector of [...chips, refused]) {
      expect(contrast(selector, value(selector, 'background')), selector).toBeGreaterThanOrEqual(AA)
    }
    for (const who of ['code', 'person']) {
      expect(contrast(`[data-who="${who}"]:is(.dx-whomark, .dx-stepmark)`, LINES, whoMark), who).toBeGreaterThanOrEqual(AA)
    }
    expect(contrast('[data-who="agent"]:is(.dx-whomark, .dx-stepmark)', LINES, whoMark)).toBeGreaterThanOrEqual(AA)
  })
})
