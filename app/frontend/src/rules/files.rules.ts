import type { Rule } from '@shared/rules/offence'
import type { SourceFile } from './source'

/** The endings a rule reads: code (`.ts`, `.tsx`), stylesheets (`.css`) and the recorded answers (`.json`). */
const READ_ENDINGS = ['.ts', '.tsx', '.css', '.json']

export const EVERY_FILE_IS_READ: Rule<SourceFile> = {
  sentence: 'Every file of src ends in .ts, .tsx, .css or .json, the endings a rule reads: a file of any other ending is read by nothing.',
  find: (file) => {
    if (READ_ENDINGS.some((ending) => file.path.endsWith(ending))) return []
    return [{ path: file.path, line: 1, found: `ends in ${file.path.slice(file.path.lastIndexOf('.'))}` }]
  },
}

export const A_JSON_FILE_IS_JSON: Rule<SourceFile> = {
  sentence: 'A .json file of src is JSON: it parses.',
  find: (file) => {
    if (!file.path.endsWith('.json')) return []
    try {
      JSON.parse(file.text)
      return []
    } catch (error) {
      return [{ path: file.path, line: 1, found: error instanceof Error ? error.message.slice(0, 60) : 'does not parse' }]
    }
  },
}

export const FILE_RULES = [EVERY_FILE_IS_READ, A_JSON_FILE_IS_JSON]
