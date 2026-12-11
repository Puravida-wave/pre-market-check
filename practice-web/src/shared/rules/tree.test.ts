// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { isTestCode } from './tree'

describe('what is test code', () => {
  it('is a file that ends in .test.ts or .test.tsx, or lies in a top folder of test code', () => {
    const tests = [
      'lib/gap.test.ts', 'shell/bar.test.tsx', 'practice/rules/types.rules.ts', 'practice/contract/replay.ts', 'practice/test/fakeApi.ts',
      'shared/rules/tree.ts', 'test/render.tsx',
    ]
    expect(tests.filter((path) => !isTestCode(path))).toEqual([])
  })

  it('is not a file of product code that lies in a folder with such a name deeper down', () => {
    const product = [
      'practice/lib/rules/money.ts', 'practice/screens/test/Screen.tsx', 'practice/screens/contract/Terms.tsx', 'components/test/Thing.tsx',
      'lib/rules/gap.ts', 'shared/ui/rules/Rule.tsx',
    ]
    expect(product.filter(isTestCode)).toEqual([])
  })
})
