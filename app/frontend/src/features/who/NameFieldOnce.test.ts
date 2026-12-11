import { describe, expect, it } from 'vitest'

/** Every file of the page that is code, as text, by its path from `src`: the tests are left out. */
const FILES = Object.entries(import.meta.glob<string>(
  ['/src/**/*.{ts,tsx}', '!/src/**/*.test.{ts,tsx}', '!/src/**/test/**'],
  { query: '?raw', import: 'default', eager: true },
)).map(([path, text]) => ({ path: path.replace('/src/', ''), text }))

describe('a name is asked in one place', () => {
  it('has one component that builds the box of the name, so that no form asks it on its own and misses what the desk can say of it', () => {
    expect(FILES.length).toBeGreaterThan(50)
    const building = FILES.filter(({ text }) => /\bNameField\b/.test(text)).map(({ path }) => path)
    expect(building).toEqual(['features/who/NameAsk.tsx'])
  })
})
