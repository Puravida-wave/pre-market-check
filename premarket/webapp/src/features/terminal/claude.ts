/** Where Claude Code stands in the panel, as a person would say it. The screen says the first three; the app says the others. */
export type ClaudeStatus = 'starting' | 'ready' | 'login' | 'question' | 'missing' | 'stopped'

export const CLAUDE_TEXT: Record<ClaudeStatus, string> = {
  starting: 'Starting Claude Code…',
  ready: 'Claude Code is ready',
  login: "Claude Code isn't signed in: type /login here",
  question: 'Claude Code has a question: answer it below',
  missing: "Claude Code isn't installed on this machine: ask the facilitator",
  stopped: 'Claude Code has stopped: press Restart Claude Code',
}

/** What each screen of Claude Code says, with no spaces and in lower case: the screen draws its gaps with cursor moves. */
const SIGNS: ReadonlyArray<readonly [ClaudeStatus, readonly string[]]> = [
  // The two questions of a first start: may it use this folder, and which text style.
  ['question', ['itrustthisfolder', 'isthisaprojectyoucreated', 'choosethetextstyle']],
  // The footer of a screen that is not signed in, the login menu, and the messages of a login that did not work.
  ['login', ['notloggedin', 'pleaserun/login', 'invalidapikey', 'selectloginmethod', "browserdidn't", 'pastecodehere']],
  // The footer of Claude Code waiting for a first message.
  ['ready', ['?forshortcuts']],
]

const squash = (text: string): string => text.replace(/\s+/g, '').toLowerCase()

/** What the visible screen shows of Claude Code, or null when it shows nothing that says. The first kind in the list above wins. */
export function readClaude(screen: string): ClaudeStatus | null {
  const seen = squash(screen)
  for (const [status, signs] of SIGNS) if (signs.some((sign) => seen.includes(sign))) return status
  return null
}

/**
 * A question that waits for a choice: the pointer is on one of its numbered choices, or the screen says how to answer it, or it asks about a call in
 * its own words above the choice Yes. Enter would take the choice the pointer is on.
 */
const asks = (seen: string): boolean =>
  /❯\d+\./.test(seen) || seen.includes('esctocancel') || seen.includes('entertoselect') || (seen.includes('doyouwantto') && seen.includes('1.yes'))

/** The line Claude Code shows for as long as it is writing an answer. */
const ANSWERING = 'esctointerrupt'

/**
 * The footer of the empty prompt line, with nothing waiting. Claude Code shows it at no other time: not while an answer is written, not at a question
 * or a list of commands, and not while something is typed on the line. It is the only screen a prompt may be typed into.
 */
const EMPTY_LINE = '?forshortcuts'

/** A question waits on the screen for a choice. */
export const questionOn = (screen: string): boolean => readClaude(screen) === 'question' || asks(squash(screen))

/**
 * Why a prompt must not be typed into Claude Code now, from what its screen shows. A question waits for a choice, and the Enter that sends a prompt
 * would answer it. An answer is still being written, and the prompt would run after it. Or the screen is not the empty prompt line: something is
 * typed there, a list is open, or it shows nothing this page knows. Null only when the screen is the empty prompt line.
 */
export function busyOn(screen: string): 'question' | 'answering' | 'unclear' | null {
  const seen = squash(screen)
  if (questionOn(screen)) return 'question'
  if (seen.includes(ANSWERING)) return 'answering'
  return seen.includes(EMPTY_LINE) ? null : 'unclear'
}
