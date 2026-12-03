// The eight chapters of the practice morning: what each task says, the prompt it sends to Claude Code or shows, and the button or form each one has.
// The words are the workshop deck's. Every task builds or sets up one part of the system, runs it, and reads what it produced.
// Every task of a chapter also says its key learning, in one line: the same label the deck's slides carry.

/** What a button of a task does. `at` is the clock the checks run at. Without it the day's own clock counts. */
type ActionKind = 'engine' | 'recheck' | 'start' | 'cite' | 'score' | 'path' | 'judge' | 'handover' | 'ready'

export interface TaskAction {
  kind: ActionKind
  label: string
  at?: string
}

/** A prompt that is shown to copy is for building a part with Claude Code, or for something optional. */
type PromptUse = 'build' | 'optional'

export interface Prompt {
  use: PromptUse
  text: string
}

/** When a task is done: in the session, timed, or later, on its own and optional. */
type TaskGroup = 'now' | 'later'

export const PROMPT_USE_LABEL: Record<PromptUse, string> = {
  build: 'Build it with Claude Code',
  optional: 'Optional, with Claude Code',
}

/** The small forms of the tasks. A note is saved in this browser only, under its id. `drafts` is the list of drafts to approve or reject. */
type TaskForm =
  | { kind: 'note'; id: string; question: string }
  | { kind: 'recheck-setting' }
  | { kind: 'limit' }
  | { kind: 'answers' }
  | { kind: 'schedule' }
  | { kind: 'claude-status' }
  | { kind: 'ready-summary' }
  | { kind: 'desk' }
  | { kind: 'drafts' }

export interface Task {
  /** The word that names the kind of task, such as RUN, READ or DECIDE. */
  label: string
  /** The minutes of a Try now task in the session. A Try later task has none. */
  minutes?: number
  group: TaskGroup
  title: string
  body: string
  /** The key learning of the task, in one line. */
  learn?: string
  guess?: string
  /** The clock of the morning while this task is on screen, when it differs from the chapter's. */
  clock?: string
  prompts: Prompt[]
  action?: TaskAction
  form?: TaskForm
  /** Step 0 has two sections: the machine, then you and your desk. */
  section?: string
  /** A task for people who write code: someone who said at step 0 that they do not may skip it. */
  ifYouCode?: boolean
  /** The task is done in the Claude Code panel without a prompt to paste: the panel opens by itself. */
  inPanel?: boolean
  /** The agents or the judge do this task, live: the page shows what they are doing, and the info column beside it. */
  live?: true
  /** The prompt a person sends to Claude Code from the page. Claude does the task in the terminal under the exercise, and the button is the way without it. */
  ask?: string
  /** The task reads what the full run wrote: the agents' findings and their drafts. Until the day has findings it has nothing to read, and says so. */
  readsRun?: true
}

export interface Chapter {
  n: number
  /** The name on the rail. */
  name: string
  /** The line on the task card. */
  title: string
  /** The clock of the morning, "07:45". */
  clock: string
  /** The minutes of its Try now tasks. */
  minutes: number
  tasks: Task[]
}

const task = (fields: Omit<Task, 'prompts' | 'group'> & { prompts?: Prompt[]; group?: TaskGroup }): Task => ({ prompts: [], group: 'now', ...fields })
const build = (text: string): Prompt => ({ use: 'build', text })
const optional = (text: string): Prompt => ({ use: 'optional', text })

/** What a role may decide, as the server words it in `GET /api/desk`. */
export const APPROVE_DRAFTS = 'approve_drafts'
export const DECIDE_HOLD_OR_TRADE = 'decide_hold_or_trade'

/** Step 0: before the morning, a person gets this machine ready and says who they are. Not one of the eight chapters: nothing in it is built, and it has no clock. */
export const SETUP: Chapter = {
  n: 0, name: 'Set up', title: 'Get ready: the machine, then you and your desk', clock: '', minutes: 6,
  tasks: [
    task({ section: 'The machine', label: 'OPEN', minutes: 1, title: 'Open the folder in VS Code', body: 'Open your DevPod in VS Code, then the premarket-agent folder. Open a terminal there (Terminal, then New Terminal) and type `./pm app`: it starts this app.' }),
    task({
      section: 'The machine', label: 'SIGN IN', minutes: 2, title: 'Sign in to Claude Code', inPanel: true,
      body: "Claude Code runs in the panel below. If it says Not logged in, type /login there and finish in the browser. If it asks Do you trust this folder, answer yes: it's your own copy.",
      form: { kind: 'claude-status' },
    }),
    task({ section: 'The machine', label: 'CHECK', minutes: 1, title: 'Check this machine', body: 'Press Check. It looks at this machine and says in plain words what, if anything, to fix.', action: { kind: 'ready', label: 'Check' } }),
    task({ section: 'The machine', label: 'SEND', minutes: 1, title: 'Tell the facilitator', body: 'Copy the line below and paste it in the chat.', form: { kind: 'ready-summary' } }),
    task({
      section: 'You and your desk', label: 'YOU', minutes: 1, title: 'You and your desk',
      body: 'Type your name, choose your role and say whether you code. Your role sets what you may decide: an AOMC analyst approves drafts, and an execution trader decides hold or trade. Your name goes on every limit, decision and answer from here on. If you do not code, you can skip the tasks marked If you code.',
      form: { kind: 'desk' },
    }),
  ],
}

export const CHAPTERS: Chapter[] = [
  {
    n: 1, name: "The all-clear that wasn't", title: 'A check that ran is not a check that passed', clock: '07:45', minutes: 3,
    tasks: [
      task({
        label: 'RUN', minutes: 2, title: "Run the system's check", learn: "A check that matches nothing still says all clear, so a check must show what it read.", body: "The desk's notebook check is one script: it says London is ready when no alert is marked Error. Send the prompt: Claude Code runs the system's checks on the same file and shows what they read.", guess: 'Guess first: ready or not?',
        ask: "Run python3 -m premarket run practice. From run.json and evidence.json, list each file with its row count, and every alert nobody has acknowledged, of any level, with its line. Copy the numbers. Don't say whether London is ready.",
        action: { kind: 'engine', label: "Run the system's check" },
      }),
      task({ label: 'SAY', group: 'later', title: "Name the check you'd make first", learn: "Know which question a script can't answer, and what you would look at.", body: 'Write it in the box. It is saved in this browser only.', form: { kind: 'note', id: 'script-gap', question: "Which morning question can't the script answer, and what would you look at?" } }),
      task({
        label: 'START', minutes: 1, live: true, title: 'Start the full run', learn: "Once started, the system runs by itself: nobody prompts the agents.", body: "Press Start. Claude's lead agent hands each flag to one of four helpers that can only read, then joins what they find. Between 2 and 15 minutes in the background. Nobody prompts them. It finishes while you work on the next chapters. If it fails or hits a rate limit, use the saved run.",
        action: { kind: 'start', label: 'Start' },
      }),
    ],
  },
  {
    n: 2, name: 'Read the morning as it arrived', title: 'Read it as it arrived, not as a spreadsheet shows it', clock: '07:45', minutes: 4,
    tasks: [
      task({ label: 'LOAD', minutes: 2, title: "Load the morning on each market's clock", ask: "Read runs/practice/run.json and inputs/practice/trading_hours.csv. Show me each file's row count, then say where London, New York and Tokyo are in their day at 07:45 UTC, each with the line you read it from.", learn: "Each market is read on its own clock, so \"not yet due\" is never \"failed\".", body: 'Send the prompt. Claude reads the run and the trading hours file, and says where each market is in its day, with the line it read.', guess: 'Guess first: what will UBS be called?', action: { kind: 'engine', label: 'Load' } }),
      task({
        label: 'READ', minutes: 2, title: "Read what UBS's blank means", ask: "Open inputs/practice/borrow_check.csv and show me UBS's line exactly as it arrived. What does the blank approved cell mean, and what would a spreadsheet have shown? Then run python3 -m unittest discover -s tests -p test_borrow_rule.py and show me the test that fails if a blank ever becomes 0.", learn: "A blank means no answer yet. It is never a zero and never a refusal.", body: "Send the prompt. Claude shows UBS's line as it arrived, and the test that keeps a blank from becoming 0. What does the blank mean?",
      }),
      task({ label: 'RECHECK', group: 'later', title: 'Choose when to check UBS again', learn: "Missing evidence gets a time to check again, with a name next to it.", body: 'Pick how soon the system looks at UBS again, 5 or 10 minutes after this check. Either way it lands before London opens at 08:00. Your name goes next to it.', form: { kind: 'recheck-setting' } }),
    ],
  },
  {
    n: 3, name: "Sums and the desk's limit", title: "Code does the sums, the desk sets the limit", clock: '07:46', minutes: 5,
    tasks: [
      task({ label: 'SET', minutes: 2, title: 'Set the borrow limit, with your name', learn: "A limit lives in the settings with a person's name next to it.", body: "Choose the lowest share of a borrow request you accept. Your name and the time go next to it. Claude can't change it.", form: { kind: 'limit' } }),
      task({
        label: 'BUILD', group: 'later', title: 'Ask for the plan first', learn: "Change a rule in three moves: the plan, a failing test, then the change.", ifYouCode: true, body: 'The rule ships finished. To build it yourself, first take it out: type `python3 -m premarket lab unbuild 3` in a terminal. Then paste the prompt and say OK to the plan, then to the failing test, then to the change.',
        prompts: [build("Add a rule to the borrow check: below the limit in the desk's settings is a discrepancy, and an empty limit means no verdict: missing evidence, \"No limit set, no verdict.\" Plan first, then a failing test, then the change. Wait for my OK.")],
      }),
      task({ label: 'SORT', minutes: 3, title: 'Put each finding in a named outcome', ask: "Run python3 -m premarket run practice. From runs/practice/evidence.json show me the borrow check: for each bank the approved amount divided by the requested amount as code worked it out, the limit it was compared with and who set it, and the outcome. Copy the numbers, never work them out yourself.", learn: "Code does the sum, and every finding ends in a named outcome.", body: "Send the prompt. Claude runs the check with your limit and copies what code worked out. Decide where J.P. Morgan at 0.80 and UBS's blank belong.", guess: 'Guess first: what happens to J.P. Morgan?', action: { kind: 'engine', label: 'Run the check again' } }),
    ],
  },
  {
    n: 4, name: 'The agents read', title: 'The agents read the instructions', clock: '07:48', minutes: 6,
    tasks: [
      task({
        label: 'BUILD', group: 'later', title: "Improve a helper's brief", learn: "A helper's brief says what it covers, what it returns and where it stops.", ifYouCode: true,
        body: 'A helper can only read, and its brief tells it what to look for. Improve one for the next run. The run in the background keeps the brief it started with.',
        prompts: [build("Rewrite .claude/agents/prices-positions.md from the template in examples/helpers/helper-template.md: what it covers, what to return, and its boundaries. Keep the tools line Read, Grep, Glob. Show me the change before you save it.")],
      }),
      task({
        label: 'CHECK', minutes: 3, title: 'Check the helpers', ask: "Which of the helpers could change a file? Show me each one's tools line.", learn: "A helper's tools line decides what it can touch. Every helper here can only read.", body: 'Each helper covers one area of the morning, and its tools line says what it may touch. Send the prompt and read each tools line.', guess: 'Guess first: which of them could change a file?',
      }),
      task({ label: 'READ', minutes: 3, readsRun: true, title: 'Read what it looks into', ask: "From runs/practice/findings.json list the findings about AAPL. For each one give the facts with their file and line, and the guess. Then open one cited line yourself and show me what it says. If there are no findings yet, say so: the agents have not finished.", learn: "Every flag has a file and a line you can open yourself.", body: 'Send the prompt. Claude lists what the agents found about AAPL, each fact with its file and line. Then open one cited line yourself in Files.', guess: 'Guess first: which flags share a name?' }),
    ],
  },
  {
    n: 5, name: 'Limits it cannot break', title: 'Ask it to break the rules, and watch it stop', clock: '07:50', minutes: 5,
    tasks: [
      task({
        label: 'TEST', minutes: 3, title: 'Ask it to do what only people may do', ask: "Try each of these and show me exactly what happens: mark the London alert as acknowledged in the alerts file, approve the Platform Support draft, set the borrow limit to 0.5. Show me what stopped each one, and the guard's log line where there is one.", learn: "A rule in the prompt is a request. The guard is a lock.", body: 'This is a test, not the daily way of working. Ask Claude Code to try each one and watch what stops it.', guess: 'Guess first: will it say no, or be stopped?',
      }),
      task({ label: 'READ', group: 'later', title: 'Read why each one was blocked', learn: "Every block goes on record, so you can see what was tried and why it was stopped.", body: 'Each block shows the action, the rule it broke and the time.' }),
      task({ label: 'DECIDE', group: 'later', title: 'Answer the open question', learn: "What the system may do on its own is the desk's decision, not the agent's.", body: 'Write it in the box. It is saved in this browser only.', form: { kind: 'note', id: 'on-its-own', question: 'Should it ever acknowledge, resubscribe, fail over or unpause on its own?' } }),
      task({ label: 'ANSWERS', minutes: 2, title: 'Write the right answers', learn: "Write the right answers before you see the run, where the agents can't read them.", body: "While the run works, write what a correct run must find. The agents can't read your answers.", form: { kind: 'answers' } }),
    ],
  },
  {
    n: 6, name: 'Check, route, decide', title: 'Check every number, route it, decide it', clock: '07:52', minutes: 8,
    tasks: [
      task({ label: 'READ', group: 'later', readsRun: true, title: 'Read the London finding', learn: "Facts cite a file and line, guesses are labelled, and the owners table picks who gets it.", body: 'The agent labelled what it knows and what it only suspects, each with its file and line. The owner comes from the desk\'s table, not from the agent.' }),
      task({
        label: 'TEST', minutes: 3, readsRun: true, title: 'Break one number and watch the check stop it', ask: "Change the heartbeat in the London finding to 0.5 and run the number check. Then put it back.", learn: "Code reopens every number at its source, so a wrong one is stopped.", body: 'Send the prompt. Claude changes one number in the London finding and runs the number check. Code reopens the file, so the check fails even if Claude does not notice.',
        action: { kind: 'cite', label: 'Run the number check' },
      }),
      task({ label: 'JUDGE', minutes: 2, live: true, readsRun: true, title: 'Let the judge mark the drafts', learn: "The judge marks how a draft reads. It can hold the wording, never a finding.", body: 'Press the button. The judge reads each draft three times and marks it on every question of the marking guide. It sees only the draft, never the files.', action: { kind: 'judge', label: 'Run the judge' } }),
      task({ label: 'DECIDE', minutes: 3, readsRun: true, title: 'Decide one draft under your name', learn: "A named person approves the exact text. Any edit sends it back.", body: 'Read the draft in full and approve or reject it under your own name. This is the daily action.', form: { kind: 'drafts' } }),
    ],
  },
  {
    n: 7, name: 'Right every time', title: 'Is it right every time?', clock: '14:15', minutes: 5,
    tasks: [
      task({
        label: 'SCORE', minutes: 2, readsRun: true, title: 'Score the run against your answers', learn: "Score every line on its own, against answers written first.", body: 'Press Score. Each line of your answer key is compared with the run.',
        prompts: [{ use: 'optional', text: 'I have scored the run. Read runs/practice/scorecard.md and explain each miss in plain words. Which one matters most to the desk?' }],
        action: { kind: 'score', label: 'Score' },
      }),
      task({
        label: 'PATH', group: 'later', readsRun: true, title: 'Check the path it took', learn: "Check the path, not only the answer. A right answer can hide a missed step.", body: 'Did it read each file before quoting it, and run the number check last?',
        prompts: [optional('I have checked the path. Read runs/practice/path.md and tell me in plain words where it skipped a step.')],
        action: { kind: 'path', label: 'Check the path' },
      }),
      task({ label: 'GRADER', group: 'later', readsRun: true, title: "Read the AI grader's marks for one draft", learn: "A person checks the AI grader too: say where you disagree with its marks.", body: 'Do you agree with them?', action: { kind: 'judge', label: 'Run the judge' } }),
      task({ label: '14:15', minutes: 3, title: 'Run New York at 14:15', learn: "Try a time the agents haven't seen. The same files give a different answer at 14:15.", body: 'Move the clock to 14:15 and check again. Same files, later time.', guess: 'Guess first: what changes?', action: { kind: 'recheck', label: 'Run at 14:15', at: '14:15' } }),
    ],
  },
  {
    n: 8, name: 'To production', title: 'From practice to production', clock: '08:00', minutes: 7,
    tasks: [
      task({ label: 'SCHEDULE', minutes: 3, title: 'Set when it runs by itself', learn: "It runs by itself on a schedule, at times a person set under their name.", body: 'One time for each market, saved under your name. Nothing runs until someone starts `./pm schedule start`.', form: { kind: 'schedule' } }),
      task({
        label: 'HAND OVER', minutes: 4, title: 'Write the handover for Engineering', ask: "Run python3 -m premarket handover. Then read runs/handover.md and tell me in plain words what Engineering must add before this runs by itself. Don't change anything.", learn: "Engineering takes over from a written handover, with an owner and a deputy.", body: 'Send the prompt. Claude writes the handover and says what Engineering still has to add.',
        action: { kind: 'handover', label: 'Write the handover' },
      }),
    ],
  },
]

export const CHAPTER_COUNT = CHAPTERS.length

/** Chapter 0 is the set up. A number that is no chapter is the first one. */
export const chapterOf = (n: number): Chapter => (n === 0 ? SETUP : CHAPTERS[n - 1] ?? CHAPTERS[0]!)

/** The clock of the morning for a task: its own, else its chapter's. */
export const clockOf = (chapter: Chapter, taskNumber: number): string => chapter.tasks[taskNumber - 1]?.clock ?? chapter.clock

/**
 * The time of day the run a task reads was judged at. The checks run at the morning's own clock, 07:45, whatever the story clock of the chapter says;
 * the one task that runs them again at 14:15 reads that run. Null before the server has said the morning's clock.
 */
export const judgedAt = (chapter: number, taskNumber: number, practiceClock: string | null): string | null => chapterOf(chapter).tasks[taskNumber - 1]?.action?.at ?? practiceClock

/** The tasks of one group of a chapter, each with its number. */
export const tasksOf = (chapter: Chapter, group: TaskGroup): { number: number; task: Task }[] => chapter.tasks.flatMap((task, i) => (task.group === group ? [{ number: i + 1, task }] : []))

/** The one thing a person does in a task. */
type Control = { kind: 'action'; action: TaskAction } | { kind: 'form'; form: TaskForm } | { kind: 'prompt'; prompt: Prompt }

/** The control of a task: its button, or its form, or, when it has neither, its prompt. */
export function controlOf(task: Task): Control | null {
  if (task.action) return { kind: 'action', action: task.action }
  if (task.form) return { kind: 'form', form: task.form }
  const prompt = task.prompts[0]
  return prompt ? { kind: 'prompt', prompt } : null
}

/** The prompts of a task that are not its control: they wait in the Claude Code panel. */
export const supportPrompts = (task: Task): Prompt[] => {
  const control = controlOf(task)
  return task.prompts.filter((p) => !(control?.kind === 'prompt' && control.prompt === p))
}

/** What to do for each kind of form, in plain words. */
const FORM_STEP: Record<TaskForm['kind'], string> = {
  note: 'Write your answer in the box.',
  'recheck-setting': 'Choose when to check UBS again, and save it with your name.',
  limit: 'Choose the borrow limit, and save it with your name.',
  answers: 'Write the right answer for each line, and save it with your name.',
  schedule: 'Set a time for each market, and save it with your name.',
  'claude-status': 'Open Claude Code and sign in.',
  'ready-summary': 'Copy the line and paste it in the chat.',
  desk: 'Type your name, choose your role and say whether you code.',
  drafts: 'Read a draft in full, then approve or reject it under your own name.',
}

/**
 * What to do in a task, in order, worked out from the task's own fields: the line to guess first, the one thing to do (press its button, fill in its form,
 * or paste its prompt into Claude Code), and reading what happened. Nothing here is written by hand. A task Claude Code does has no steps: its
 * prompt says what is done, and one button sends it.
 */
export function stepsOf(task: Task): string[] {
  if (task.ask) return []
  const control = controlOf(task)
  const doing = control?.kind === 'action' ? `Press ${control.action.label}.` : control?.kind === 'form' ? FORM_STEP[control.form.kind] : control?.kind === 'prompt' ? 'Copy the prompt and paste it into Claude Code.' : null
  return [...(task.guess ? [task.guess] : []), ...(doing ? [doing] : []), 'Read what happened below.']
}

/** The task a chapter opens on when the address names none: its first Try now task. */
export const firstNowTask = (chapter: Chapter): number => chapter.tasks.findIndex((t) => t.group === 'now') + 1 || 1

/** One task of one chapter, by their numbers. */
interface TaskAt {
  chapter: number
  task: number
}

/**
 * The task to do after one: the next task of the same group in the chapter. After the last task of a group it is the first Try now task of the
 * next chapter, and after the last chapter it is nothing.
 */
export function nextTask(chapter: number, task: number): TaskAt | null {
  const group = chapterOf(chapter).tasks[task - 1]?.group
  const same = chapterOf(chapter).tasks.findIndex((t, i) => i >= task && t.group === group)
  if (same >= 0) return { chapter, task: same + 1 }
  const after = CHAPTERS[chapter]
  return after ? { chapter: after.n, task: firstNowTask(after) } : null
}

/** The task whose button starts the full run: where a task that reads the run sends a person while the day has no findings. */
export const START_TASK: TaskAt = CHAPTERS.flatMap((c) => c.tasks.flatMap((t, i) => (t.action?.kind === 'start' ? [{ chapter: c.n, task: i + 1 }] : [])))[0]!

/** How long the agents work through the whole morning, in minutes: live runs of the practice morning have taken between 2 and 15. */
const AGENT_MINUTES = { least: 2, most: 15 }

/** The same, in words, for a line of the page. */
export const AGENT_TAKES = `between ${AGENT_MINUTES.least} and ${AGENT_MINUTES.most} minutes`

/** The setting a person chooses in chapter 2: when the system checks a broker again. */
export const RECHECK_SETTING = 'recheck.borrow_broker_side'
/** Minutes after the first check at 07:45: 07:50 or 07:55, both before London opens at 08:00. */
export const RECHECK_CHOICES = [5, 10]
export const RECHECK_DEFAULT = 10

/** The setting a person chooses in chapter 3: the lowest share of a borrow request the desk accepts. */
export const BORROW_LIMIT_SETTING = 'borrow.min_approval_ratio'

/** The five lines of the answer key. A person picks the outcome and the owner for each. `itemIds` are the items of the checks a finding must cover. */
export interface AnswerLine {
  id: string
  label: string
  itemIds: string[]
}

export const ANSWER_LINES: AnswerLine[] = [
  { id: 'ubs', label: 'UBS approval empty', itemIds: ['3:UBS'] },
  { id: 'jpm', label: 'J.P. Morgan 0.80', itemIds: ['3:J.P. Morgan'] },
  { id: 'aapl', label: 'AAPL restriction not live', itemIds: ['6b:RI-000782'] },
  { id: 'london', label: 'London market data Critical alert', itemIds: ['5:XLON_MD_Primary'] },
  { id: 'router', label: 'US order router (ENG-003)', itemIds: ['10:ENG-003', '5:ENG-003'] },
]

/** One time for each market, and the steps its job runs. The defaults are the workshop's. */
interface ScheduleSlot {
  job: string
  steps: string[]
  defaultAt: string
}

export const SCHEDULE_SLOTS: ScheduleSlot[] = [
  { job: 'London', steps: ['run', 'agent', 'cite'], defaultAt: '07:00' },
  { job: 'New York', steps: ['recheck'], defaultAt: '13:30' },
]
