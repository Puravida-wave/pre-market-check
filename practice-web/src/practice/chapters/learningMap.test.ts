// @vitest-environment node
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { CHAPTERS, SETUP } from './content'

const map = readFileSync(new URL('../../../../docs/learning-map.md', import.meta.url), 'utf8')

/** One chapter of the map, from its heading to the next one. */
const sectionOf = (heading: string): string => map.split(/^## /m).find((s) => s.startsWith(heading)) ?? ''

/** The numbered lines under "Key learning on each task" of one chapter of the map, each as "LABEL · sentence". */
function linesOf(chapter: number): string[] {
  const block = sectionOf(`Chapter ${chapter} · `).split('**Key learning on each task**')[1]?.split('\n\n')[0] ?? ''
  return [...block.matchAll(/^\d+\. (.+)$/gm)].map((m) => m[1]!)
}

describe('the key learnings of the tasks', () => {
  it('are the learning map\'s, word for word and task by task, in every chapter', () => {
    for (const c of CHAPTERS) expect(linesOf(c.n), `chapter ${c.n}`).toEqual(c.tasks.map((t) => `${t.label} · ${t.learn}`))
  })

  it('are none at step 0, in the map and in the app', () => {
    expect(sectionOf('Step 0 · ')).toContain('**Key learning on each task:** none.')
    expect(SETUP.tasks.every((t) => t.learn === undefined)).toBe(true)
  })
})
