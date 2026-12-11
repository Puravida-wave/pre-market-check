// @vitest-environment node
import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { APP_FOLDER, DESIGN_FOLDER, SAMPLED_FOLDERS, TOKENS_FILE, inFolder, place, rootOf, rootOfTarget, type Root } from './layout'
import { readTree } from './tree'

const ROOTS: readonly Root[] = ['shared', 'practice']

describe('the layout table places every file in one root', () => {
  it('proof: a file lies in the root of its first folder, and a file outside the two in none', () => {
    expect(rootOf('shared/ui/Button.tsx')).toBe('shared')
    expect(rootOf('practice/chapters/A.tsx')).toBe('practice')
    expect(rootOf('dashboard/App.tsx')).toBeUndefined()
    expect(rootOf('chapters/A.tsx')).toBeUndefined()
    expect(rootOf('main.tsx')).toBeUndefined()
  })

  it('proof: a folder named like a root but deeper down is not that root', () => {
    expect(rootOf('chapters/shared/A.tsx')).toBeUndefined()
    expect(rootOf('practice/shared/A.tsx')).toBe('practice')
    expect(rootOf('practicex/A.tsx')).toBeUndefined()
  })

  it('proof: a file is placed where its path lies, and keeps what it was read as', () => {
    expect(place({ path: 'shared/lib/time.ts', text: 'x' })).toEqual({ path: 'shared/lib/time.ts', text: 'x', root: 'shared' })
    expect(place({ path: 'main.tsx', text: 'y' }).root).toBeUndefined()
  })

  it('proof: a file of the App, which has no folder of src, is placed where its reader says', () => {
    expect(place({ path: 'features/evals/queries.ts', text: 'z' }, 'app')).toEqual({ path: 'features/evals/queries.ts', text: 'z', root: 'app' })
    expect(place({ path: 'shared/lib/time.ts', text: 'x' }, 'app').root).toBe('app')
  })

  it('proof: an import that reaches the folder of the App from src is the App, whatever lies under it, and another way out of src is no root', () => {
    expect(rootOfTarget('../../app/frontend/src/lib/time')).toBe('app')
    expect(rootOfTarget('../../app')).toBe('app')
    expect(rootOfTarget('../../apps/frontend/src/lib/time')).toBeUndefined()
    expect(rootOfTarget('../../server/wall')).toBeUndefined()
    expect(rootOfTarget('shared/lib/time')).toBe('shared')
    expect(rootOfTarget('practice/state/p')).toBe('practice')
  })

  it('proof: a folder is in a folder only below it', () => {
    expect(inFolder('shared/design/tokens.css', DESIGN_FOLDER)).toBe(true)
    expect(inFolder('shared/designs/tokens.css', DESIGN_FOLDER)).toBe(false)
    expect(inFolder(DESIGN_FOLDER, DESIGN_FOLDER)).toBe(false)
  })

  describe('under the layout of the guide', () => {
    const code = readTree(['.ts', '.tsx'])
    it('reads the source it holds', () => expect(code.length).toBeGreaterThan(50))
    it.each(ROOTS)('holds files in %s', (root) => expect(code.some((file) => rootOf(file.path) === root)).toBe(true))
    it('names the folder of the App, three folders above src, and it is there', () => {
      const src = fileURLToPath(new URL('../../', import.meta.url))
      expect(rootOfTarget(`${APP_FOLDER}/frontend/src/main`)).toBe('app')
      expect(existsSync(`${src}${APP_FOLDER}/frontend`)).toBe(true)
    })
    it('names a tokens file that lies in the design folder of shared, and that is there', () => {
      expect(inFolder(TOKENS_FILE, DESIGN_FOLDER)).toBe(true)
      expect(rootOf(TOKENS_FILE)).toBe('shared')
      expect(readTree(['.css']).map((file) => file.path)).toContain(TOKENS_FILE)
    })
    it.each(SAMPLED_FOLDERS)('names a folder that holds files: %s', (folder) => {
      expect(code.some((file) => inFolder(file.path, folder))).toBe(true)
    })
  })
})
