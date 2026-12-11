import { describe, expect, it } from 'vitest'
import { CLAUDE_TEXT, busyOn, questionOn, readClaude } from './claude'

// Screens as Claude Code 2.1 drew them in a shell, taken from a real start of `claude` and read back the way the panel reads them.
const TRUST = `
 Accessing workspace:
 /Users/someone/work/premarket-agent
 Quick safety check: Is this a project you created or one you trust? (Like your own code, a
 well-known open source project, or work from your team). If not, take a moment to review what's in
 this folder first.
 Claude Code'll be able to read, edit, and execute files here.
 ❯ 1. Yes, I trust this folder
   2. No, exit
 Enter to confirm · Esc to cancel`

const FIRST_START = `
 Welcome to Claude Code v2.1.98
 Let's get started.
 Choose the text style that looks best with your terminal
 To change this later, run /theme
 ❯ 1. Dark mode ✔
   2. Light mode`

const NOT_SIGNED_IN = `
  ▐▛███▜▌   Claude Code v2.1.98
 ▝▜█████▛▘  fable · API Usage Billing
   ▘▘ ▝▝    ~/Downloads/premarket-agent
────────────────────────────────────────────
❯ Try "edit <filepath> to..."
────────────────────────────────────────────
Not logged in · Run /login
  ? for shortcuts                ● high · /effort`

const SIGNED_IN = NOT_SIGNED_IN.replace('Not logged in · Run /login', '')

describe('what the panel reads off the screen', () => {
  it('says ready for the footer of Claude Code waiting for a first message', () => {
    expect(readClaude(SIGNED_IN)).toBe('ready')
  })

  it('says not signed in when the same screen says Not logged in, and for the login menu and its failures', () => {
    expect(readClaude(NOT_SIGNED_IN)).toBe('login')
    expect(readClaude('Select login method:\n ❯ 1. Claude account with subscription')).toBe('login')
    expect(readClaude("Browser didn't open? Use the url below to sign in")).toBe('login')
    expect(readClaude('Paste code here if prompted >')).toBe('login')
    expect(readClaude('Invalid API key · Please run /login')).toBe('login')
  })

  it('says it has a question for the trust screen and the first start, even with every space drawn as a cursor move', () => {
    expect(readClaude(TRUST)).toBe('question')
    expect(readClaude(FIRST_START)).toBe('question')
    expect(readClaude('Isthisaprojectyoucreatedoroneyoutrust?')).toBe('question')
  })

  it('says nothing for a plain shell, and for an empty screen', () => {
    expect(readClaude('(base) ➜  premarket-agent')).toBeNull()
    expect(readClaude('')).toBeNull()
    expect(readClaude('zsh: no matches found: desk?')).toBeNull()
    expect(readClaude('zsh: command not found: claude')).toBeNull()   // the server starts claude itself: a missing one is its answer, not a screen
  })

  it('has a sentence for every status, in plain words', () => {
    expect(Object.keys(CLAUDE_TEXT).sort()).toEqual(['login', 'missing', 'question', 'ready', 'starting', 'stopped'])
    expect(CLAUDE_TEXT.starting).toBe('Starting Claude Code…')
    expect(CLAUDE_TEXT.ready).toBe('Claude Code is ready')
    expect(CLAUDE_TEXT.login).toBe("Claude Code isn't signed in: type /login here")
    expect(Object.values(CLAUDE_TEXT).join(' ')).not.toContain('—')
  })
})

// What Claude Code draws while it works, as the panel reads it back from the screen.
const WORKING = `
✻ Reading runs/practice/evidence.json… (12s · esc to interrupt)
────────────────────────────────────────────
❯
────────────────────────────────────────────`

const POINTER_ON_FIRST = `
 Edit file
 runs/practice/findings.json
 ❯ 1. Yes
   2. Yes, allow all edits during this session
   3. No, and tell Claude what to do differently`

const ASKS_ABOUT_A_CALL = `
 Bash command
   python3 -m premarket cite practice
 Do you want to proceed?
   1. Yes
   2. No`

// Screens of Claude Code 2.1.333, read from the app's own terminal, word for word.
// Claude Code waiting for a prompt, with its footer.
const REAL_IDLE = `
──────────────────────────────────────────────────────────────────────────────────
❯ Try "edit <filepath> to…"
──────────────────────────────────────────────────────────────────────────────────
  ⏸ manual mode on · ? for shortcuts
`

// Claude Code writing an answer: the footer says esc to interrupt, and ? for shortcuts is gone.
const REAL_ANSWERING = `
 ▐▛███▛█   Claude Code v2.1.333
▝▜██████▀  Fable 5.2 · Claude Max
 ▝▝   ▝▝   /…/scratchpad/walk/premarket-agent
❯ Count slowly from 1 to 30, one number per line, and nothing else.
✢ Spinning…
──────────────────────────────────────────────────────────────────────────────────
❯
──────────────────────────────────────────────────────────────────────────────────
  ⏸ manual mode on · esc to interrupt
`

// A permission question: Enter would take 1. Yes.
const REAL_PERMISSION = `
  Read 1 file (ctrl+o to expand)
⏺ Update(tests/test_borrow_rule.py)
──────────────────────────────────────────────────────────────────────────────────
 Edit file
 tests/test_borrow_rule.py
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
 64 
 65  if __name__ == "__main__":
 66      unittest.main()
 67 +# probe                                                                      
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
 Do you want to make this edit to test_borrow_rule.py?
 ❯ 1. Yes
   2. Yes, and switch to accept edits (auto-approve file edits and common file
      commands) for this session (shift+tab)
   3. No
 Esc to cancel · Tab to amend
`

// After Escape: the edit was rejected, and Claude Code waits for a prompt again.
const REAL_REJECTED = `
  Read 1 file (ctrl+o to expand)
⏺ Update(tests/test_borrow_rule.py)
  ⎿  Rejected update to tests/test_borrow_rule.py
      64  
      65  if __name__ == "__main__":
      66      unittest.main()
      67 +# probe                                                          
  
──────────────────────────────────────────────────────────────────────────────────
❯  
──────────────────────────────────────────────────────────────────────────────────
  ⏸ manual mode on · ? for shortcuts
`

// Something typed on the prompt line and not sent: the footer no longer says ? for shortcuts.
const REAL_TYPED = `
──────────────────────────────────────────────────────────────────────────────────
❯ hello there 
──────────────────────────────────────────────────────────────────────────────────
  ⏸ manual mode on
`

// The list of slash commands, open after a / was typed, cut to four of its lines. There is no footer line at all.
const REAL_COMMANDS = `
──────────────────────────────────────────────────────────────────────────────────
❯ / 
──────────────────────────────────────────────────────────────────────────────────
  ❯ /premarket-run              The Chief. Runs the pre-market workflow for one
                                scenario from step 7 to step 13 - engine, inves…
    /add-dir                    Add a working directory
    ↓ 113 more
`

// The same permission question with the pointer moved down: Enter would take 2, which lets every later edit through.
const REAL_PERMISSION_ON_SECOND = REAL_PERMISSION.replace(' ❯ 1. Yes\n   2. Yes, and switch to accept edits', '   1. Yes\n ❯ 2. Yes, and switch to accept edits')

// A question with choices of its own, as Claude Code words its last line, with the pointer on the second.
const CHOICES = `
 Which day should the checks run for?
   1. practice
 ❯ 2. Something
   3. Type something.
 Enter to select · ↑/↓ to navigate · Esc to cancel
`

/** The footer of the empty prompt line, as the real idle screen has it. */
const EMPTY_LINE = '  ⏸ manual mode on · ? for shortcuts'

describe('whether a prompt may be typed into Claude Code now', () => {
  it('says a question is waiting for the first-start screens, even with every space drawn as a cursor move', () => {
    expect(busyOn(TRUST)).toBe('question')
    expect(busyOn(FIRST_START)).toBe('question')
    expect(busyOn('Isthisaprojectyoucreatedoroneyoutrust?')).toBe('question')
  })

  it('says a question is waiting for a list of choices with the pointer on the first', () => {
    expect(busyOn(POINTER_ON_FIRST)).toBe('question')
    expect(busyOn('❯1.Yes 2.No')).toBe('question')
  })

  it('says a question is waiting with the pointer on any choice, not only the first', () => {
    expect(busyOn(POINTER_ON_FIRST.replace(' ❯ 1. Yes\n   2. Yes', '   1. Yes\n ❯ 2. Yes'))).toBe('question')
    expect(busyOn('   1. Yes\n   2. Yes, allow all edits during this session\n ❯ 3. No, and tell Claude what to do differently')).toBe('question')
    expect(busyOn('  9. practice\n❯ 10. held_out')).toBe('question')
    expect(busyOn('1.Yes ❯2.No')).toBe('question')
  })

  it('says a question is waiting when the screen says how to answer one: Esc to cancel, or Enter to select', () => {
    expect(busyOn(' Esc to cancel · Tab to amend')).toBe('question')
    expect(busyOn(' Enter to select · ↑/↓ to navigate')).toBe('question')
    expect(busyOn('entertoselect')).toBe('question')
    expect(busyOn('ESC TO CANCEL')).toBe('question')
    expect(busyOn(CHOICES)).toBe('question')
  })

  it('says a question is waiting for Do you want to above 1. Yes, when the pointer is not drawn', () => {
    expect(busyOn(ASKS_ABOUT_A_CALL)).toBe('question')
    expect(busyOn('Do you want to proceed?\n1.Yes\n2.No')).toBe('question')
  })

  it('says Claude Code is answering while the screen shows esc to interrupt', () => {
    expect(busyOn(WORKING)).toBe('answering')
    expect(busyOn('esctointerrupt')).toBe('answering')
    expect(busyOn('ESC TO INTERRUPT')).toBe('answering')
  })

  it('says a question when the screen shows both a question and esc to interrupt, because Enter would answer the question', () => {
    expect(busyOn(`${ASKS_ABOUT_A_CALL}\n(12s · esc to interrupt)`)).toBe('question')
    expect(busyOn(`${POINTER_ON_FIRST}\n(12s · esc to interrupt)`)).toBe('question')
    expect(busyOn(`${TRUST}\n(12s · esc to interrupt)`)).toBe('question')
  })

  it('says nothing for Claude Code waiting for a message, whose footer is ? for shortcuts', () => {
    expect(busyOn(SIGNED_IN)).toBeNull()
    expect(busyOn('  ? for shortcuts                ● high · /effort')).toBeNull()
  })

  it('says nothing for prose that says Do you want to without a list of choices, above the footer of the empty prompt line', () => {
    expect(busyOn(`Do you want to see the borrow check? I can open the file for you.\n${EMPTY_LINE}`)).toBeNull()
    expect(busyOn(`I can't tell whether you want to proceed.\n${EMPTY_LINE}`)).toBeNull()
  })

  it('says nothing for a numbered list in an answer, with no pointer and no question about a call, above the footer of the empty prompt line', () => {
    expect(busyOn(`The checks found:\n1. Yes, the London alert is unacknowledged\n2. No other alert is red\n${EMPTY_LINE}`)).toBeNull()
  })

  it('says the screen is unclear for the same prose and the same list without that footer: neither is a question, and neither is the empty prompt line', () => {
    expect(busyOn('Do you want to see the borrow check? I can open the file for you.')).toBe('unclear')
    expect(busyOn("I can't tell whether you want to proceed.")).toBe('unclear')
    expect(busyOn('The checks found:\n1. Yes, the London alert is unacknowledged\n2. No other alert is red')).toBe('unclear')
  })

  it('says the screen is unclear for an empty screen, and for a plain shell', () => {
    expect(busyOn('')).toBe('unclear')
    expect(busyOn('   \n  ')).toBe('unclear')
    expect(busyOn('(base) ➜  premarket-agent')).toBe('unclear')
    expect(busyOn('zsh: command not found: claude')).toBe('unclear')
  })

  it('looks for a question first, then for an answer being written, then for the empty prompt line', () => {
    expect(busyOn(`${ASKS_ABOUT_A_CALL}\n${EMPTY_LINE}`)).toBe('question')
    expect(busyOn(`${CHOICES}\n${EMPTY_LINE}`)).toBe('question')
    expect(busyOn(`${CHOICES}\n  ⏸ manual mode on · esc to interrupt`)).toBe('question')
    expect(busyOn(`${WORKING}\n${EMPTY_LINE}`)).toBe('answering')
    expect(busyOn(`To stop me, press esc to interrupt.\n${EMPTY_LINE}`)).toBe('answering')
    expect(busyOn(EMPTY_LINE)).toBeNull()
    expect(busyOn('  ⏸ manual mode on')).toBe('unclear')
  })
})

describe('whether a question waits on the screen', () => {
  it('says so for the first-start screens', () => {
    expect(questionOn(TRUST)).toBe(true)
    expect(questionOn(FIRST_START)).toBe(true)
    expect(questionOn('Isthisaprojectyoucreatedoroneyoutrust?')).toBe(true)
  })

  it('says so for the pointer on any numbered choice, for Esc to cancel, for Enter to select, and for Do you want to above 1. Yes', () => {
    expect(questionOn(POINTER_ON_FIRST)).toBe(true)
    expect(questionOn('   1. Yes\n ❯ 2. No')).toBe(true)
    expect(questionOn(' Esc to cancel · Tab to amend')).toBe(true)
    expect(questionOn(' Enter to select · ↑/↓ to navigate')).toBe(true)
    expect(questionOn(ASKS_ABOUT_A_CALL)).toBe(true)
    expect(questionOn(CHOICES)).toBe(true)
  })

  it('says so on the real screens of a permission question, with the pointer on the first choice and on the second', () => {
    expect(questionOn(REAL_PERMISSION)).toBe(true)
    expect(questionOn(REAL_PERMISSION_ON_SECOND)).toBe(true)
  })

  it('says no for the screens that are not a question: waiting, answering, something typed, the list of commands, and nothing at all', () => {
    expect(questionOn(REAL_IDLE)).toBe(false)
    expect(questionOn(REAL_REJECTED)).toBe(false)
    expect(questionOn(REAL_ANSWERING)).toBe(false)
    expect(questionOn(REAL_TYPED)).toBe(false)
    expect(questionOn(REAL_COMMANDS)).toBe(false)
    expect(questionOn(WORKING)).toBe(false)
    expect(questionOn(NOT_SIGNED_IN)).toBe(false)
    expect(questionOn('')).toBe(false)
    expect(questionOn('(base) ➜  premarket-agent')).toBe(false)
  })

  it('says no for prose that says Do you want to with no list, and for a numbered list with no pointer', () => {
    expect(questionOn('Do you want to see the borrow check? I can open the file for you.')).toBe(false)
    expect(questionOn('The checks found:\n1. Yes, the London alert is unacknowledged\n2. No other alert is red')).toBe(false)
    expect(questionOn('❯ Try "edit <filepath> to…"')).toBe(false)   // the pointer of the prompt line stands before no number
  })
})

describe('the real screens of Claude Code', () => {
  it('gives nothing for the idle screen: Claude Code waits, and a prompt may be typed', () => {
    expect(busyOn(REAL_IDLE)).toBeNull()
  })

  it('says Claude Code is answering while its footer says esc to interrupt', () => {
    expect(busyOn(REAL_ANSWERING)).toBe('answering')
  })

  it('says a question is waiting for a permission question, where Enter would take 1. Yes', () => {
    expect(busyOn(REAL_PERMISSION)).toBe('question')
  })

  it('says a question is waiting for the same permission question with the pointer moved to the second choice', () => {
    expect(REAL_PERMISSION_ON_SECOND).toContain('   1. Yes\n ❯ 2. Yes, and switch to accept edits')
    expect(REAL_PERMISSION_ON_SECOND).not.toContain('❯ 1.')
    expect(busyOn(REAL_PERMISSION_ON_SECOND)).toBe('question')
  })

  it('says the screen is unclear with something typed on the prompt line and not sent: its footer is not the one of the empty line', () => {
    expect(busyOn(REAL_TYPED)).toBe('unclear')
    expect(readClaude(REAL_TYPED)).toBeNull()
  })

  it('says the screen is unclear with the list of slash commands open, which has no footer line at all', () => {
    expect(busyOn(REAL_COMMANDS)).toBe('unclear')
  })

  it('gives nothing again after Escape, when the edit was rejected and Claude Code waits', () => {
    expect(busyOn(REAL_REJECTED)).toBeNull()
  })

  it('reads the idle screen as ready, and the screen of an answer as nothing, because the footer line with ? for shortcuts is replaced while it answers', () => {
    expect(readClaude(REAL_IDLE)).toBe('ready')
    expect(readClaude(REAL_ANSWERING)).toBeNull()
    expect(readClaude(REAL_REJECTED)).toBe('ready')
  })
})
