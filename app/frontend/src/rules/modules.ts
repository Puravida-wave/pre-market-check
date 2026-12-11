import { importsOf as importsFrom, type Import } from '@shared/rules/modules'
import type { Parsed } from '@shared/rules/syntax'

export type { Import }

/** Every import and re-export of a file of `src`: the targets are counted from `src/`, so a file of `lib/` is `lib/...`. */
export function importsOf(file: Parsed): Import[] {
  return importsFrom(file)
}
