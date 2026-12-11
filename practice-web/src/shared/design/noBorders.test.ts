// @vitest-environment node
import { readdirSync, readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const dir = new URL('./', import.meta.url)
const files = readdirSync(dir).filter((name) => name.endsWith('.css'))
const css = (name: string) => readFileSync(new URL(name, dir), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** Every `property: value` of one kind in a file, with the rule it sits in. */
function declarations(name: string, property: RegExp): { rule: string; property: string; value: string }[] {
  const out: { rule: string; property: string; value: string }[] = []
  for (const match of css(name).matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const rule = match[1]!.trim().replace(/\s+/g, ' ')
    for (const part of match[2]!.split(';')) {
      const at = part.indexOf(':')
      if (at < 0) continue
      const prop = part.slice(0, at).trim()
      if (property.test(prop)) out.push({ rule, property: prop, value: part.slice(at + 1).trim() })
    }
  }
  return out
}

// Corner shape, box sizing and the table's cell gap are not lines. Everything else called border must be off.
const BORDER = /^(?:-\w+-)?border(?!-radius$|-box$|-spacing$|-collapse$)/
const OFF = /^(?:none|0|0 none|transparent)$/
const FOCUS_RING = /^2px solid var\(--focus\)$/

describe('the style sheets have no border lines', () => {
  it('finds the style sheets', () => {
    expect(files.sort()).toEqual(['base.css', 'chapter.css', 'components.css', 'flow.css', 'panels.css', 'pipeline.css', 'shell.css', 'tokens.css', 'visuals.css'])
  })

  for (const name of files) {
    it(`${name}: every border is off`, () => {
      const on = declarations(name, BORDER).filter((d) => !OFF.test(d.value))
      expect(on, on.map((d) => `${d.rule} { ${d.property}: ${d.value} }`).join('\n')).toEqual([])
    })

    it(`${name}: the only outline is the keyboard focus ring`, () => {
      const odd = declarations(name, /^outline$/).filter((d) => !OFF.test(d.value) && !FOCUS_RING.test(d.value))
      expect(odd, odd.map((d) => `${d.rule} { outline: ${d.value} }`).join('\n')).toEqual([])
      for (const d of declarations(name, /^outline$/).filter((d) => FOCUS_RING.test(d.value))) {
        expect(d.rule, `${d.rule} draws a focus ring`).toMatch(/:focus-visible|:has\(:focus-visible\)/)
      }
    })
  }

  it('draws no outline with a shadow ring either: no 0 0 0 shadow of one or two pixels in a component', () => {
    const rings = files.filter((n) => n !== 'tokens.css').flatMap((n) => declarations(n, /^box-shadow$/).filter((d) => /(^|,\s*)0 0 0 [12]px/.test(d.value)).map((d) => `${n}: ${d.rule}`))
    expect(rings).toEqual([])
  })

  it('shades every second row of the file table, faintly', () => {
    const rows = declarations('panels.css', /^background$/).filter((d) => d.rule.includes('table.grid tbody tr:nth-child(even) td'))
    expect(rows).toHaveLength(1)
    expect(rows[0]!.value).toBe('var(--row-alt)')
  })
})
