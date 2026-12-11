import type { Schema } from '../../api/types'

// The answers of GET and POST /terminal by the names of the server's document. A part of an answer is named from the answer it is in.

/** What the Terminal says before a person types: the lines the guard allows, the lines typed before, and whether a question to Claude can be asked. */
export type Terminal = Schema<'Terminal'>
export type AllowedLine = Terminal['allowed'][number]
export type TypedLine = NonNullable<Terminal['history']>[number]
export type ClaudeQuestions = NonNullable<Terminal['claude']>
/** How one line ended: its exit code, its seconds, the end of what it printed, and what a question cost. */
export type LineRan = Schema<'LineRan'>
/** What a person sends to run one line: the day it is run for (when the address names one), the line, and who sends it. */
export type TerminalBody = Schema<'TerminalBody'>
