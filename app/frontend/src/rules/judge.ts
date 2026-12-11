import { show, type Rule } from '@shared/rules/offence'
import { parse } from '@shared/rules/syntax'
import { BOUNDARY_RULES } from './boundaries.rules'
import { NO_DEFAULT_FOR_A_REQUIRED_FIELD } from './defaults.rules'
import { FILE_RULES } from './files.rules'
import { IMPORT_RULES } from './imports.rules'
import { NUMBER_RULES } from './numbers.rules'
import { SAFETY_RULES } from './safety.rules'
import { GENERATED_FILES, isComponentFile, isTestCode, type SourceFile } from './source'
import { COMPONENT_RULES, SIZE_RULES } from './structure.rules'
import { appTokens, STYLE_RULES, TOKENS_SHEET, tokensOnly } from './styles.rules'
import { TEST_RULES } from './tests.rules'
import { TYPE_RULES } from './types.rules'

/** Every rule that judges a script alone, whatever its kind. The tests of the rules read the same lists: a rule is added there, and it is judged here. */
const EVERY_SCRIPT = [...SIZE_RULES, ...NUMBER_RULES, NO_DEFAULT_FOR_A_REQUIRED_FIELD, ...TYPE_RULES, ...SAFETY_RULES, ...IMPORT_RULES, ...BOUNDARY_RULES]

function failures<Input>(rules: readonly Rule<Input>[], input: Input): string[] {
  return rules.flatMap((rule) => rule.find(input).map((offender) => show(rule.sentence, offender)))
}

/**
 * Every place one file of `src` breaks a rule, as the failure lines of the tests: `path:line  sentence  (what was found)`. The path counts from `src`.
 * The quality hook asks this after an edit. A file a tool writes is nobody's to fix, so it has no failure here, as it has none in the tests.
 */
export function judgeFile(file: SourceFile): string[] {
  if (GENERATED_FILES.includes(file.path)) return []
  const ending = failures(FILE_RULES, file)
  if (file.path === TOKENS_SHEET) return ending
  if (file.path.endsWith('.css')) return [...ending, ...failures([...STYLE_RULES, tokensOnly(appTokens())], file)]
  if (!/\.tsx?$/.test(file.path)) return ending
  const script = parse(file)
  return [
    ...ending,
    ...failures(EVERY_SCRIPT, script),
    ...(isComponentFile(file.path) ? failures(COMPONENT_RULES, script) : []),
    ...(isTestCode(file.path) ? failures(TEST_RULES, script) : []),
  ]
}
