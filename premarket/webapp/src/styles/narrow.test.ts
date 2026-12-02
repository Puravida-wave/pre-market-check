// @vitest-environment node
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const dir = new URL('./', import.meta.url)
const css = (name: string) => readFileSync(new URL(name, dir), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** The declarations of the rules whose selector is exactly this one, anywhere in the file, joined. */
function declarationsOf(text: string, selector: string): string {
  const out: string[] = []
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (match[1]!.trim().replace(/\s+/g, ' ') === selector) out.push(match[2]!)
  }
  return out.join(';')
}

/** What is inside the media query for windows up to this width. */
function narrow(text: string, width: number): string {
  const start = text.indexOf(`@media (max-width: ${width}px) {`)
  if (start < 0) return ''
  let depth = 0
  for (let i = text.indexOf('{', start); i < text.length; i++) {
    if (text[i] === '{') depth += 1
    if (text[i] === '}' && --depth === 0) return text.slice(text.indexOf('{', start) + 1, i)
  }
  return ''
}

describe('the page in a narrow window', () => {
  const all = ['base.css', 'shell.css', 'chapter.css'].map(css).join('\n')

  it('has no fixed minimum width on the page, the shell or the column of a task', () => {
    for (const selector of ['body', '.app', '.body', '.main', '.main-scroll', '.chapter-view', '.top', '.exercise', '.output', '.supports']) {
      expect(declarationsOf(all, selector), selector).not.toMatch(/(^|;)\s*min-width:\s*\d{3,}px/)
    }
    expect(css('base.css')).not.toMatch(/min-width:\s*\d{3,}px/)
  })

  it('lets the column shrink below its content, so that a wide table or line scrolls or wraps inside its card and never sideways on the page', () => {
    expect(declarationsOf(css('shell.css'), '.main')).toMatch(/min-width:\s*0/)
    expect(declarationsOf(css('shell.css'), '.main-scroll')).toMatch(/min-width:\s*0/)
    expect(declarationsOf(css('base.css'), 'body')).toMatch(/overflow-wrap:\s*break-word/)
    expect(declarationsOf(css('chapter.css'), '.exercise-bar')).toMatch(/flex-wrap:\s*wrap/)
    expect(declarationsOf(css('chapter.css'), '.supports-row')).toMatch(/flex-wrap:\s*wrap/)
    expect(declarationsOf(css('chapter.css'), '.support-btn')).toMatch(/max-width:\s*100%/)   // the Terminal button names its status, and a long one wraps in the button
    expect(declarationsOf(css('pipeline.css'), '.pipe-scroll')).toMatch(/overflow-x:\s*auto/)
  })

  it('lets the layer table and its log wrap under each other until both fit, and stacks each request\'s layers under it in a narrow window', () => {
    const css = (name: string) => readFileSync(new URL(name, dir), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
    const visuals = css('visuals.css')
    expect(declarationsOf(visuals, '.layers')).toMatch(/display:\s*flex/)
    expect(declarationsOf(visuals, '.layers')).toMatch(/flex-wrap:\s*wrap/)
    expect(declarationsOf(visuals, '.layers-main')).toMatch(/flex:\s*1 1 440px/)
    expect(declarationsOf(visuals, '.layers-log')).toMatch(/min-width:\s*0/)
    expect(declarationsOf(visuals, '.vtable-layers td')).toMatch(/min-width:\s*64px/)
    const stacked = narrow(visuals, 600)
    expect(stacked).toMatch(/\.vtable-layers tbody tr \{[^}]*grid-template-columns:\s*repeat\(3, minmax\(0, 1fr\)\)/)
    expect(stacked).toMatch(/\.vtable-layers td::before \{[^}]*content:\s*attr\(data-layer-name\)/)
  })

  it('puts the two count strips side by side only where both rows of boxes fit, and never lets the result pill wrap onto a row of its own', () => {
    // At 1280 and 1440 pixels the page is narrower than two strips side by side, so they stack and each row fits; at 390 each arrow wraps with its box.
    expect(declarationsOf(css('visuals.css'), '.strips')).toMatch(/grid-template-columns:\s*repeat\(auto-fit, minmax\(min\(100%, 680px\), 1fr\)\)/)
    expect(declarationsOf(css('visuals.css'), '.strip-steps')).toMatch(/flex-wrap:\s*wrap/)
    expect(declarationsOf(css('visuals.css'), '.strip-steps li[data-verdict]')).toMatch(/max-width:\s*none/)
    expect(narrow(css('visuals.css'), 900)).toMatch(/\.strips[^{]*\{[^}]*grid-template-columns:\s*minmax\(0, 1fr\)/)
  })

  it('stacks the page under 900 pixels: one column, the page scrolling as a whole, the chapters as one compact picker above the content', () => {
    const rules = narrow(css('shell.css'), 900)
    expect(rules).toMatch(/\.body \{[^}]*grid-template-columns:\s*minmax\(0, 1fr\)/)
    expect(rules).toMatch(/\.app \{[^}]*height:\s*auto/)
    expect(rules).toMatch(/\.app \{[^}]*overflow-x:\s*clip/)
    expect(rules).toMatch(/\.main-scroll \{[^}]*overflow:\s*visible/)
    expect(rules).toMatch(/\.rail-list[^{]*\{[^}]*display:\s*none/)
    expect(rules).toMatch(/\.rail-picker \{[^}]*display:\s*block/)
    expect(declarationsOf(css('shell.css'), '.rail-picker')).toMatch(/display:\s*none/)   // the list is the way round in a wide window
  })
})
