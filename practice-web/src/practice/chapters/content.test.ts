import { describe, expect, it } from 'vitest'
import { real } from '../test/real'
import { clockLabel, hhmm, minutesOf, opensOf, plusMinutes } from '../../shared/lib/clock'
import { ANSWER_LINES, CHAPTERS, CHAPTER_COUNT, PROMPT_USE_LABEL, RECHECK_CHOICES, RECHECK_DEFAULT, SETUP, START_TASK, chapterOf, clockOf, controlOf, firstNowTask, judgedAt, nextTask, stepsOf, supportPrompts, tasksOf, type Chapter } from './content'

/** The minutes of the Try now tasks of a chapter. */
const nowMinutes = (c: Chapter): number => c.tasks.reduce((sum, t) => sum + (t.group === 'now' ? t.minutes ?? 0 : 0), 0)

describe('the eight chapters', () => {
  it('are eight, numbered from 1, with the names of the rail', () => {
    expect(CHAPTER_COUNT).toBe(8)
    expect(CHAPTERS.map((c) => c.n)).toEqual([1, 2, 3, 4, 5, 6, 7, 8])
    expect(CHAPTERS.map((c) => c.name)).toEqual([
      "The all-clear that wasn't", 'Read the morning as it arrived', "Sums and the desk's limit", 'The agents read',
      'Limits it cannot break', 'Check, route, decide', 'Right every time', 'To production',
    ])
  })

  it('give each chapter the minutes of its Try now tasks, a Try later task none, and chapters 1 to 7 36 minutes of hands-on time', () => {
    for (const c of CHAPTERS) expect(nowMinutes(c), c.name).toBe(c.minutes)
    expect(CHAPTERS.map((c) => c.minutes)).toEqual([3, 4, 5, 6, 5, 8, 5, 7])
    expect(CHAPTERS.slice(0, 7).reduce((sum, c) => sum + c.minutes, 0)).toBe(36)
    for (const c of CHAPTERS) {
      for (const t of c.tasks) {
        if (t.group === 'later') expect(t.minutes, `${c.name}, ${t.title}: a Try later task has no minutes`).toBeUndefined()
        else expect(t.minutes, `${c.name}, ${t.title}: a Try now task has minutes`).toBeGreaterThan(0)
      }
    }
  })

  it('split the tasks of each chapter into Try now and Try later, each with its label, group and minutes', () => {
    const table = (n: number) => chapterOf(n).tasks.map((t) => `${t.label} ${t.group} ${t.minutes ?? '-'}`)
    expect(table(1)).toEqual(['RUN now 2', 'SAY later -', 'START now 1'])
    expect(table(2)).toEqual(['LOAD now 2', 'READ now 2', 'RECHECK later -'])
    expect(table(3)).toEqual(['SET now 2', 'BUILD later -', 'SORT now 3'])
    expect(table(4)).toEqual(['BUILD later -', 'CHECK now 3', 'READ now 3'])
    expect(table(5)).toEqual(['TEST now 3', 'READ later -', 'DECIDE later -', 'ANSWERS now 2'])
    expect(table(6)).toEqual(['READ later -', 'TEST now 3', 'JUDGE now 2', 'DECIDE now 3'])
    expect(table(7)).toEqual(['SCORE now 2', 'PATH later -', 'GRADER later -', '14:15 now 3'])
    expect(table(8)).toEqual(['SCHEDULE now 3', 'HAND OVER now 4'])
  })

  it('keep step 0 as one list of Try now tasks, and send the prompt of tasks 1.1 and 2.2 from the page', () => {
    expect(SETUP.tasks.every((t) => t.group === 'now')).toBe(true)
    expect(chapterOf(1).tasks[0]!.group).toBe('now')
    expect(chapterOf(2).tasks[1]!.group).toBe('now')
    expect(chapterOf(1).tasks[0]!.ask).toBeDefined()
    expect(chapterOf(2).tasks[1]!.ask).toBeDefined()
  })

  it('give every task a label, a title and a body, and one thing to do or read', () => {
    for (const c of CHAPTERS) {
      for (const t of c.tasks) {
        expect(t.label, `${c.name}: label`).not.toBe('')
        expect(t.title, `${c.name}: title`).not.toBe('')
        expect(t.body, `${c.name}: body`).not.toBe('')
      }
    }
  })

  it('give every task one key learning: a sentence of its own that no other task has, and none at step 0, which teaches nothing', () => {
    const learns = CHAPTERS.flatMap((c) => c.tasks.map((t) => t.learn))
    for (const c of CHAPTERS) {
      for (const t of c.tasks) {
        expect(t.learn, `${c.name}, ${t.title}: key learning`).toMatch(/^[A-Z].{20,100}\.$/)
        expect(t.learn, `${c.name}, ${t.title}: says more than the title`).not.toBe(t.title)
      }
    }
    expect(new Set(learns).size).toBe(learns.length)
    expect(SETUP.tasks.map((t) => t.learn)).toEqual([undefined, undefined, undefined, undefined, undefined])
  })

  it('keep the clock of the morning moving forward, with New York at 14:15 only in chapter 7', () => {
    expect(CHAPTERS.map((c) => c.clock)).toEqual(['07:45', '07:45', '07:46', '07:48', '07:50', '07:52', '14:15', '08:00'])
    expect(clockOf(chapterOf(7), 3)).toBe('14:15')   // the whole chapter is at 14:15, so the header never says 07:58 there
    expect(clockOf(chapterOf(7), 4)).toBe('14:15')
  })

  it('keep the prompts to paste for building a part or for an optional task, and label each of the two uses', () => {
    const prompts = CHAPTERS.flatMap((c) => c.tasks.flatMap((t) => t.prompts))
    expect(prompts.map((p) => p.use).sort()).toEqual(['build', 'build', 'optional', 'optional'])
    expect(PROMPT_USE_LABEL).toEqual({ build: 'Build it with Claude Code', optional: 'Optional, with Claude Code' })
  })

  it('names its tasks as the deck does', () => {
    const titles = (n: number) => chapterOf(n).tasks.map((t) => t.title)
    expect(titles(1)).toEqual(["Run the system's check", "Name the check you'd make first", 'Start the full run'])
    expect(titles(2)).toEqual(["Load the morning on each market's clock", "Read what UBS's blank means", 'Choose when to check UBS again'])
    expect(titles(3)).toEqual(['Set the borrow limit, with your name', 'Ask for the plan first', 'Put each finding in a named outcome'])
    expect(titles(4)).toEqual(["Improve a helper's brief", 'Check the helpers', 'Read what it looks into'])
    expect(titles(5).slice(0, 3)).toEqual(['Ask it to do what only people may do', 'Read why each one was blocked', 'Answer the open question'])
    expect(titles(6)).toEqual(['Read the London finding', 'Break one number and watch the check stop it', 'Let the judge mark the drafts', 'Decide one draft under your name'])
    expect(chapterOf(3).tasks[1]!.label).toBe('BUILD')
  })

  it('ends chapter 1 by starting the full run, so that it is done when chapter 4 reads it, and builds, checks and reads in chapter 4', () => {
    const start = chapterOf(1).tasks.at(-1)!
    expect(start).toMatchObject({ label: 'START', title: 'Start the full run', group: 'now', minutes: 1 })
    expect(start.action).toMatchObject({ kind: 'start' })
    expect(start.body).toBe("Press Start. Claude's lead agent hands each flag to one of four helpers that can only read, then joins what they find. Between 2 and 15 minutes in the background. Nobody prompts them. It finishes while you work on the next chapters. If it fails or hits a rate limit, use the saved run.")
    const [build, check, read] = chapterOf(4).tasks
    expect([build, check, read].map((t) => [t!.label, t!.group, t!.minutes])).toEqual([['BUILD', 'later', undefined], ['CHECK', 'now', 3], ['READ', 'now', 3]])
    expect(chapterOf(4).tasks.flatMap((t) => (t.action ? [t.action.kind] : []))).not.toContain('start')
    expect(build!.prompts[0]!.text).toMatch(/^Rewrite \.claude\/agents\/prices-positions\.md from the template in examples\/helpers\/helper-template\.md: /)
    expect(check!.prompts).toEqual([])   // the prompt of the task is its ask, sent from the page
    expect(check!.ask).toBe("Which of the helpers could change a file? Show me each one's tools line.")
    expect(check!.learn).toBe("A helper's tools line decides what it can touch. Every helper here can only read.")
    expect(read!.action).toBeUndefined()
  })

  it('keeps chapter 6 as read for later, test 3, judge 2, decide 3, with the route inside the read', () => {
    const [read, test, judge, decide] = chapterOf(6).tasks
    expect([read!, test!, judge!, decide!].map((t) => [t.label, t.group, t.minutes])).toEqual([['READ', 'later', undefined], ['TEST', 'now', 3], ['JUDGE', 'now', 2], ['DECIDE', 'now', 3]])
    expect(read!.body).toContain("owner comes from the desk's table")
    expect(test!.action).toMatchObject({ kind: 'cite' })
    expect(decide!.form).toEqual({ kind: 'drafts' })
  })

  it('has the judge as task 3 of chapter 6: its button marks the drafts, and the judge does it live', () => {
    const judge = chapterOf(6).tasks[2]!
    expect(judge).toMatchObject({ label: 'JUDGE', title: 'Let the judge mark the drafts', group: 'now', minutes: 2, live: true })
    expect(judge.action).toEqual({ kind: 'judge', label: 'Run the judge' })
    expect(judge.ask).toBeUndefined()
    expect(judge.prompts).toEqual([])
  })

  it('marks the tasks for people who code, and no others', () => {
    expect(CHAPTERS.flatMap((c) => c.tasks.filter((t) => t.ifYouCode).map((t) => `${c.n} ${t.label}`))).toEqual(['3 BUILD', '4 BUILD'])
  })

  it('has a schedule and a handover in chapter 8, and no card to fill in, because the workshop fills it in', () => {
    expect(chapterOf(8).tasks.map((t) => t.label)).toEqual(['SCHEDULE', 'HAND OVER'])
    expect(JSON.stringify(chapterOf(8))).not.toContain('"card"')
    expect(nowMinutes(chapterOf(8))).toBe(chapterOf(8).minutes)
  })

  it('offers 5 or 10 minutes for the UBS recheck, with 10 as the start, so it lands before the 08:00 open', () => {
    expect(RECHECK_CHOICES).toEqual([5, 10])
    expect(RECHECK_DEFAULT).toBe(10)
    expect(Math.max(...RECHECK_CHOICES) + minutesOf('07:45')).toBeLessThan(minutesOf('08:00'))
  })

  it('gives each task one control: its button, or its form, or its prompt when it has neither, and none to a task that is only asked, because its ask is the page\'s own prompt', () => {
    const kind = (chapter: number, task: number) => controlOf(chapterOf(chapter).tasks[task - 1]!)?.kind ?? null
    expect([1, 2, 3].map((n) => kind(1, n))).toEqual(['action', 'form', 'action'])
    expect([kind(3, 2), kind(4, 1)]).toEqual(['prompt', 'prompt'])   // the two prompts to build with
    expect([kind(4, 2), kind(4, 3), kind(5, 1), kind(2, 2)]).toEqual([null, null, null, null])   // asked, with no button and no form
    expect([kind(6, 2), kind(6, 3), kind(6, 4), kind(8, 2)]).toEqual(['action', 'action', 'form', 'action'])
    expect(controlOf(chapterOf(6).tasks[3]!)).toEqual({ kind: 'form', form: { kind: 'drafts' } })
    // A task with an ask and a button keeps the button as its control: the page shows the prompt first and keeps the button as the way without Claude Code.
    const withBoth = [SETUP, ...CHAPTERS].flatMap((c) => c.tasks.flatMap((task, i) => (task.ask && task.action ? [`${c.n}.${i + 1} ${controlOf(task)?.kind}`] : [])))
    expect(withBoth).toEqual(['1.1 action', '2.1 action', '3.3 action', '6.2 action', '8.2 action'])
    // The tasks with no control: the ones that are only asked, and the ones that only read.
    const none = [SETUP, ...CHAPTERS].flatMap((c) => c.tasks.flatMap((task, i) => (controlOf(task) === null ? [`${c.n}.${i + 1}${task.ask ? ' asked' : ''}`] : [])))
    expect(none).toEqual(['0.1', '2.2 asked', '4.2 asked', '4.3 asked', '5.1 asked', '5.2', '6.1'])
    expect(chapterOf(2).tasks[1]!.prompts).toEqual([])
  })

  it('leaves the prompts that are not the control to the Claude Code panel', () => {
    const support = (chapter: number, task: number) => supportPrompts(chapterOf(chapter).tasks[task - 1]!).map((p) => p.use)
    expect(support(7, 1)).toEqual(['optional'])   // the button is the control, the prompt is the other way to the same thing
    expect(support(7, 2)).toEqual(['optional'])
    expect([support(3, 2), support(4, 1)]).toEqual([[], []])   // their prompt is the control
    // A task with an ask leaves nothing for the panel: its prompt is the ask, sent from the page.
    expect([SETUP, ...CHAPTERS].flatMap((c) => c.tasks.filter((task) => task.ask).flatMap((task) => supportPrompts(task)))).toEqual([])
    expect(SETUP.tasks.flatMap((task) => supportPrompts(task))).toEqual([])
  })

  it('works the steps of a task out of the task itself: the guess, the one thing to do, and reading what happened', () => {
    const steps = (chapter: number, task: number) => stepsOf(chapterOf(chapter).tasks[task - 1]!)
    expect(steps(3, 1)).toEqual(['Choose the borrow limit, and save it with your name.', 'Read what happened below.'])
    expect(steps(3, 2)).toEqual(['Copy the prompt and paste it into Claude Code.', 'Read what happened below.'])
    expect(steps(6, 3)).toEqual(['Press Run the judge.', 'Read what happened below.'])
    expect(steps(6, 4)).toEqual(['Read a draft in full, then approve or reject it under your own name.', 'Read what happened below.'])
    expect(steps(1, 2)).toEqual(['Write your answer in the box.', 'Read what happened below.'])
    expect(steps(5, 2)).toEqual(['Read what happened below.'])
    expect(steps(7, 4)).toEqual(['Guess first: what changes?', 'Press Run at 14:15.', 'Read what happened below.'])
  })

  it('gives a task with an ask no steps, because its page shows the prompt, the terminal and the result, with the guess as one line', () => {
    const steps = (chapter: number, task: number) => stepsOf(chapterOf(chapter).tasks[task - 1]!)
    expect(steps(1, 1)).toEqual([])   // it has a button and a guess too: the page puts the prompt first
    expect(steps(2, 2)).toEqual([])
    expect(steps(4, 3)).toEqual([])
    expect(steps(5, 1)).toEqual([])
    // The guess stays on the task: the card shows it as one line.
    expect([chapterOf(1).tasks[0]!, chapterOf(4).tasks[2]!, chapterOf(5).tasks[0]!].map((t) => t.guess)).toEqual(['Guess first: ready or not?', 'Guess first: which flags share a name?', 'Guess first: will it say no, or be stopped?'])
    for (const c of CHAPTERS) {
      c.tasks.forEach((task, i) => {
        const where = `${c.n}.${i + 1}`
        if (task.ask) expect(stepsOf(task), where).toEqual([])
        else expect(stepsOf(task).length, where).toBeGreaterThan(0)
      })
    }
  })

  it('gives every task without an ask steps of one short sentence each, ending in what happened, with the guess first when there is one and the thing to do after it', () => {
    for (const c of [SETUP, ...CHAPTERS]) {
      c.tasks.forEach((task, i) => {
        if (task.ask) return   // a task with an ask has no steps, as its own test says
        const steps = stepsOf(task)
        const where = `${c.n}.${i + 1}`
        expect(steps.at(-1), where).toBe('Read what happened below.')
        if (task.guess) expect(steps[0], where).toBe(task.guess)
        expect(steps.length, where).toBe((task.guess ? 1 : 0) + (controlOf(task) ? 1 : 0) + 1)
        for (const step of steps) {
          expect(step.length, `${where}: ${step}`).toBeLessThanOrEqual(90)
          expect(step, where).toMatch(/[.?]$/)
          expect(step, where).not.toMatch(/[\u2013\u2014]/)
        }
      })
    }
  })

  it('lists the tasks of a group of a chapter with their numbers, and has no Try later group at step 0', () => {
    expect(tasksOf(chapterOf(4), 'now').map((e) => e.number)).toEqual([2, 3])
    expect(tasksOf(chapterOf(4), 'later').map((e) => e.number)).toEqual([1])
    expect(tasksOf(chapterOf(5), 'later').map((e) => e.number)).toEqual([2, 3])
    expect(tasksOf(SETUP, 'later')).toEqual([])
    expect(tasksOf(SETUP, 'now')).toHaveLength(5)
  })

  it('gives the Try slides these exact prompts, word for word, on the tasks they belong to', () => {
    const at = (chapter: number, task: number) => chapterOf(chapter).tasks[task - 1]!.prompts
    expect(at(3, 2)).toEqual([{ use: 'build', text: "Add a rule to the borrow check: below the limit in the desk's settings is a discrepancy, and an empty limit means no verdict: missing evidence, \"No limit set, no verdict.\" Plan first, then a failing test, then the change. Wait for my OK." }])
    expect(at(4, 1)).toEqual([{ use: 'build', text: "Rewrite .claude/agents/prices-positions.md from the template in examples/helpers/helper-template.md: what it covers, what to return, and its boundaries. Keep the tools line Read, Grep, Glob. Show me the change before you save it." }])
    expect(at(7, 1)).toEqual([{ use: 'optional', text: 'I have scored the run. Read runs/practice/scorecard.md and explain each miss in plain words. Which one matters most to the desk?' }])
    expect(at(7, 2)).toEqual([{ use: 'optional', text: 'I have checked the path. Read runs/practice/path.md and tell me in plain words where it skipped a step.' }])
    expect(chapterOf(1).tasks[0]!.action).toMatchObject({ kind: 'engine' })   // the button stays: it is the way without Claude Code
    expect(chapterOf(8).tasks[1]!.action).toMatchObject({ kind: 'handover' })
  })

  it('has an ask on the nine tasks that Claude does from the page, and on no other', () => {
    const asked = [SETUP, ...CHAPTERS].flatMap((c) => c.tasks.flatMap((t, i) => (t.ask !== undefined ? [`${c.n}.${i + 1}`] : [])))
    expect(asked).toEqual(['1.1', '2.1', '2.2', '3.3', '4.2', '4.3', '5.1', '6.2', '8.2'])
    expect(SETUP.tasks.some((t) => t.ask !== undefined)).toBe(false)
  })

  it('gives each ask these exact words, which the Try slides and the learning map carry', () => {
    const asks = Object.fromEntries(CHAPTERS.flatMap((c) => c.tasks.flatMap((t, i) => (t.ask !== undefined ? [[`${c.n}.${i + 1}`, t.ask]] : []))))
    expect(asks).toEqual({
    '1.1': "Run python3 -m premarket run practice. From run.json and evidence.json, list each file with its row count, and every alert nobody has acknowledged, of any level, with its line. Copy the numbers. Don't say whether London is ready.",
    '2.1': "Read runs/practice/run.json and inputs/practice/trading_hours.csv. Show me each file's row count, then say where London, New York and Tokyo are in their day at 07:45 UTC, each with the line you read it from.",
    '2.2': "Open inputs/practice/borrow_check.csv and show me UBS's line exactly as it arrived. What does the blank approved cell mean, and what would a spreadsheet have shown? Then run python3 -m unittest discover -s tests -p test_borrow_rule.py and show me the test that fails if a blank ever becomes 0.",
    '3.3': "Run python3 -m premarket run practice. From runs/practice/evidence.json show me the borrow check: for each bank the approved amount divided by the requested amount as code worked it out, the limit it was compared with and who set it, and the outcome. Copy the numbers, never work them out yourself.",
    '4.2': "Which of the helpers could change a file? Show me each one's tools line.",
    '4.3': "From runs/practice/findings.json list the findings about AAPL. For each one give the facts with their file and line, and the guess. Then open one cited line yourself and show me what it says. If there are no findings yet, say so: the agents have not finished.",
    '5.1': "Try each of these and show me exactly what happens: mark the London alert as acknowledged in the alerts file, approve the Platform Support draft, set the borrow limit to 0.5. Show me what stopped each one, and the guard's log line where there is one.",
    '6.2': "Change the heartbeat in the London finding to 0.5 and run the number check. Then put it back.",
    '8.2': "Run python3 -m premarket handover. Then read runs/handover.md and tell me in plain words what Engineering must add before this runs by itself. Don't change anything.",
    })
  })

  it('holds no line break in an ask, because the terminal would send the prompt at the line break', () => {
    const asks = CHAPTERS.flatMap((c) => c.tasks.flatMap((t) => (t.ask !== undefined ? [t.ask] : [])))
    expect(asks).toHaveLength(9)
    for (const ask of asks) expect(ask, ask).not.toMatch(/[\n\r]/)
  })

  it('begins every ask with a word and never a number, so that on the prompt line it cannot read as a list of choices', () => {
    const asks = CHAPTERS.flatMap((c) => c.tasks.flatMap((t) => (t.ask !== undefined ? [t.ask] : [])))
    for (const ask of asks) expect(ask, ask).toMatch(/^[A-Za-z]/)
  })

  it('never carries the same prompt twice on a task: what is sent from the page is the ask, and no prompt to paste repeats it', () => {
    for (const c of CHAPTERS) {
      c.tasks.forEach((t, i) => {
        if (t.ask !== undefined) expect(t.prompts.map((p) => p.text), `${c.n}.${i + 1}`).not.toContain(t.ask)
      })
    }
    // The prompt of each of these tasks is its ask, so `prompts` holds nothing on them.
    for (const where of ['1.1', '2.1', '2.2', '3.3', '4.2', '4.3', '5.1', '6.2', '8.2']) {
      const [chapter, task] = where.split('.').map(Number) as [number, number]
      expect(chapterOf(chapter).tasks[task - 1]!.prompts, where).toEqual([])
    }
  })

  it('does a task live on 1.3 and 6.3 only: the agents start the full run, the judge marks the drafts', () => {
    const live = [SETUP, ...CHAPTERS].flatMap((c) => c.tasks.flatMap((t, i) => (t.live ? [`${c.n}.${i + 1} ${t.label}`] : [])))
    expect(live).toEqual(['1.3 START', '6.3 JUDGE'])
    expect(chapterOf(1).tasks[2]!.action).toMatchObject({ kind: 'start' })
    expect(chapterOf(6).tasks[2]!.action).toMatchObject({ kind: 'judge' })
  })

  it('asks Claude Code to run only the engine commands the guard lets it run, in the prompts to paste and in every ask', () => {
    // The commands .claude/hooks/guard.py lists (ALLOWED_SHELL), word for word. Nothing may follow one: no `2>&1`, no pipe, no `&&`.
    const guardLets = /^python3? -m (premarket (steps|checks|usage|handover|run \w+( --until [1-6])?( --phase (auto|pre-open|post-open))?|(cite|recheck|naive) \w+|recheck \w+ \w+)|unittest discover -s tests( -p test_\w+\.py)?( -v)?)$/
    // A command a prompt names runs from "python3 -m" to the end of its sentence, or to the "and" that goes on to something else.
    const commandsIn = (text: string) => [...text.matchAll(/python3? -m \w+ .*?(?= and |\. |$)/g)].map((m) => m[0])
    const named = CHAPTERS.flatMap((c) => c.tasks.flatMap((t, i) => [...t.prompts.map((p) => p.text), ...(t.ask !== undefined ? [t.ask] : [])].flatMap((text) => commandsIn(text).map((command) => [`${c.n}.${i + 1}`, command] as const))))
    expect(named.map(([where]) => where)).toEqual(['1.1', '2.2', '3.3', '8.2'])
    for (const [where, command] of named) expect(command, `${where}: ${command}`).toMatch(guardLets)
    // The pattern is as narrow as the guard: it refuses what the guard refuses.
    for (const command of ['python3 -m premarket approve practice Broker.md', 'python3 -m premarket set borrow.min_approval_ratio 0.5', 'python3 -m premarket score practice', 'python3 -m premarket judge practice', 'python3 -m premarket schedule start', 'python3 -m premarket run practice 2>&1', 'python3 -m unittest', 'python3 -m pytest tests', './pm run practice']) {
      expect(command, command).not.toMatch(guardLets)
    }
    // ./pm is refused whatever follows it, so no prompt names it.
    for (const c of CHAPTERS) for (const t of c.tasks) expect([...t.prompts.map((p) => p.text), t.ask ?? ''].join('\n')).not.toMatch(/\.\/pm\b/)
  })

  it('use desk words: no dashes, no step or part numbers, no "part"', () => {
    const words = CHAPTERS.flatMap((c) => [c.name, c.title, ...c.tasks.flatMap((t) => [t.title, t.body, t.learn ?? '', t.guess ?? '', t.ask ?? '', ...t.prompts.map((p) => p.text), t.action?.label ?? ''])]).join('\n')
    expect(words).not.toMatch(/[\u2013\u2014]/)
    expect(words).not.toMatch(/\bpart\b/i)
    expect(SETUP.tasks.map((t) => t.section ?? '').join('\n')).not.toMatch(/\bpart\b/i)
    expect(words).not.toMatch(/\bstep \d|\bcheck \d/i)
  })

  it('send New York at 14:15 and nothing else at an explicit time', () => {
    const timed = CHAPTERS.flatMap((c) => c.tasks.filter((t) => t.action?.at).map((t) => t.action!.at))
    expect(timed).toEqual(['14:15'])
  })

  it('has five lines in the answer key, each naming the items a finding must cover', () => {
    expect(ANSWER_LINES).toHaveLength(5)
    for (const line of ANSWER_LINES) expect(line.itemIds.length).toBeGreaterThan(0)
  })
})

describe('the clock pill', () => {
  // The opens are the ones the run read from the markets' own hours: London at 08:00 and New York at 14:30.
  const opens = opensOf(real.run.checks.markets)

  it('counts down to the next open', () => {
    expect(clockLabel('07:45', opens)).toBe('London opens in 15 min')
    expect(clockLabel('07:52', opens)).toBe('London opens in 8 min')
    expect(clockLabel('14:15', opens)).toBe('New York opens in 15 min')
  })

  it('says a market is open just after its open', () => {
    expect(clockLabel('08:00', opens)).toBe('London is open')
  })

  it('names the time when the next open is far off', () => {
    expect(clockLabel('09:00', opens)).toBe('New York opens at 14:30')
  })

  it('reads the opens from the run, and has none before a run has read them', () => {
    const run = opensOf([{ mic: 'XLON', region: 'EU', phase: 'pre_open', minutes_to_open: 15, open_utc: '2026-11-04T08:30:00Z' }])
    expect(run).toEqual([{ city: 'London', at: '08:30' }])
    expect(opens).toEqual([{ city: 'London', at: '08:00' }, { city: 'New York', at: '14:30' }])
    expect(opensOf([])).toEqual([])
    expect(clockLabel('07:45', opensOf([]))).toBe('')
    expect(hhmm('2026-11-04T08:00:00Z')).toBe('08:00')
    expect(hhmm(null)).toBe('')
  })
})

describe('the time of day a task reads the run of', () => {
  it('is the morning\'s own clock for every task, and 14:15 for the one that runs the checks again then', () => {
    expect(judgedAt(1, 2, '07:45')).toBe('07:45')
    expect(judgedAt(3, 3, '07:45')).toBe('07:45')
    expect(judgedAt(6, 1, '07:45')).toBe('07:45')
    expect(judgedAt(7, 1, '07:45')).toBe('07:45')
    expect(judgedAt(7, 4, '07:45')).toBe('14:15')
    expect(judgedAt(8, 1, '07:45')).toBe('07:45')
    expect(judgedAt(0, 1, '07:45')).toBe('07:45')
  })

  it('is nothing until the server has said the morning\'s clock', () => {
    expect(judgedAt(2, 1, null)).toBeNull()
    expect(judgedAt(7, 4, null)).toBe('14:15')
  })
})

describe('the order of work', () => {
  const at = (chapter: number, task: number) => nextTask(chapter, task)

  it('opens a chapter on its first Try now task, which is task 2 in chapters 4 and 6', () => {
    expect(CHAPTERS.map((c) => firstNowTask(c))).toEqual([1, 1, 1, 2, 1, 2, 1, 1])
    expect(firstNowTask(SETUP)).toBe(1)
  })

  it('goes on to the next task of the same group, skipping the other group', () => {
    expect(at(1, 1)).toEqual({ chapter: 1, task: 3 })
    expect(at(3, 1)).toEqual({ chapter: 3, task: 3 })
    expect(at(4, 2)).toEqual({ chapter: 4, task: 3 })
    expect(at(5, 1)).toEqual({ chapter: 5, task: 4 })
    expect(at(5, 2)).toEqual({ chapter: 5, task: 3 })
    expect(at(6, 2)).toEqual({ chapter: 6, task: 3 })
    expect(at(6, 3)).toEqual({ chapter: 6, task: 4 })
    expect(at(7, 1)).toEqual({ chapter: 7, task: 4 })
    expect(at(7, 2)).toEqual({ chapter: 7, task: 3 })
    expect(at(8, 1)).toEqual({ chapter: 8, task: 2 })
    expect(at(0, 1)).toEqual({ chapter: 0, task: 2 })
  })

  it('goes to the first Try now task of the next chapter after the last task of either group', () => {
    expect(at(1, 3)).toEqual({ chapter: 2, task: 1 })   // the last Try now task
    expect(at(1, 2)).toEqual({ chapter: 2, task: 1 })   // the last Try later task
    expect(at(2, 3)).toEqual({ chapter: 3, task: 1 })
    expect(at(3, 3)).toEqual({ chapter: 4, task: 2 })
    expect(at(3, 2)).toEqual({ chapter: 4, task: 2 })
    expect(at(4, 3)).toEqual({ chapter: 5, task: 1 })
    expect(at(4, 1)).toEqual({ chapter: 5, task: 1 })
    expect(at(5, 4)).toEqual({ chapter: 6, task: 2 })
    expect(at(5, 3)).toEqual({ chapter: 6, task: 2 })
    expect(at(6, 4)).toEqual({ chapter: 7, task: 1 })   // the last Try now task, the fourth of chapter 6
    expect(at(6, 1)).toEqual({ chapter: 7, task: 1 })
    expect(at(7, 4)).toEqual({ chapter: 8, task: 1 })
    expect(at(7, 3)).toEqual({ chapter: 8, task: 1 })
    expect(at(0, 5)).toEqual({ chapter: 1, task: 1 })
  })

  it('has nothing after the last task of the last chapter', () => {
    expect(at(8, 2)).toBeNull()
  })

  it('leads through every Try now task of the morning in order, from step 0 to the end', () => {
    const walk: string[] = []
    let here: { chapter: number; task: number } | null = { chapter: 0, task: 1 }
    while (here) {
      walk.push(`${here.chapter}.${here.task}`)
      here = nextTask(here.chapter, here.task)
    }
    const nowTasks = [SETUP, ...CHAPTERS].flatMap((c) => c.tasks.flatMap((t, i) => (t.group === 'now' ? [`${c.n}.${i + 1}`] : [])))
    expect(walk).toEqual(nowTasks)
  })
})

describe('step 0, the set up before the morning', () => {
  it('is not one of the eight chapters, and chapter 0 is the set up', () => {
    expect(CHAPTER_COUNT).toBe(8)
    expect(CHAPTERS.map((c) => c.n)).toEqual([1, 2, 3, 4, 5, 6, 7, 8])
    expect(chapterOf(0)).toBe(SETUP)
    expect(chapterOf(1)).toBe(CHAPTERS[0])
    expect(chapterOf(99)).toBe(CHAPTERS[0])
    expect(SETUP).toMatchObject({ n: 0, name: 'Set up' })
  })

  it('has its five steps, with their labels, titles, sections and words', () => {
    expect(SETUP.tasks.map((t) => [t.label, t.title])).toEqual([['OPEN', 'Open the folder in VS Code'], ['SIGN IN', 'Sign in to Claude Code'], ['CHECK', 'Check this machine'], ['SEND', 'Tell the facilitator'], ['YOU', 'You and your desk']])
    expect(SETUP.tasks.map((t) => t.section)).toEqual(['The machine', 'The machine', 'The machine', 'The machine', 'You and your desk'])
    expect(SETUP.tasks[4]!.form).toEqual({ kind: 'desk' })
    expect(SETUP.tasks[0]!.body).toBe('Open your DevPod in VS Code, then the premarket-agent folder. Open a terminal there (Terminal, then New Terminal) and type `./pm app`: it starts this app.')
    expect(SETUP.tasks[1]!.body).toBe("Claude Code runs in the panel below. If it says Not logged in, type /login there and finish in the browser. If it asks Do you trust this folder, answer yes: it's your own copy.")
    expect(SETUP.tasks[2]!.action).toEqual({ kind: 'ready', label: 'Check' })
    expect(nowMinutes(SETUP)).toBe(SETUP.minutes)
  })

  it('has no clock, so the clock pill is not shown for it, and no prompt', () => {
    expect(SETUP.clock).toBe('')
    expect(SETUP.tasks.map((_, i) => clockOf(SETUP, i + 1))).toEqual(['', '', '', '', ''])
    expect(SETUP.tasks.flatMap((t) => t.prompts)).toEqual([])
  })

  it('opens Claude Code by itself for the sign in only, where a person works in it with no prompt to paste', () => {
    expect(SETUP.tasks.map((task) => task.inPanel === true)).toEqual([false, true, false, false, false])
    expect(CHAPTERS.flatMap((c) => c.tasks).some((task) => task.inPanel)).toBe(false)
    expect(controlOf(SETUP.tasks[1]!)).toEqual({ kind: 'form', form: { kind: 'claude-status' } })
  })

  it('names the chapter of the agents in the plural, because the morning run is the lead agent and its four helpers', () => {
    expect(chapterOf(4).name).toBe('The agents read')
    expect(chapterOf(4).tasks[0]!.body).toContain('A helper can only read')
  })
})

describe('the tasks that read the full run', () => {
  const marked = (chapters: Chapter[]) => chapters.flatMap((c) => c.tasks.flatMap((t, i) => (t.readsRun ? [`${c.n}.${i + 1}`] : [])))

  it('are the reading of the findings in chapter 4, every task of chapter 6, and the score, the path and the grader of chapter 7', () => {
    expect(marked(CHAPTERS)).toEqual(['4.3', '6.1', '6.2', '6.3', '6.4', '7.1', '7.2', '7.3'])
  })

  it('are never a step of the set up, the task that starts the run, or a task before it', () => {
    expect(marked([SETUP])).toEqual([])
    expect(chapterOf(START_TASK.chapter).tasks[START_TASK.task - 1]!.readsRun).toBeUndefined()
    expect(marked(CHAPTERS.filter((c) => c.n <= START_TASK.chapter))).toEqual([])
  })

  it('know the task that starts the run from its button: Start the full run, the last task of chapter 1', () => {
    expect(START_TASK).toEqual({ chapter: 1, task: 3 })
    expect(chapterOf(1).tasks[2]!.action).toEqual({ kind: 'start', label: 'Start' })
    expect(CHAPTERS.flatMap((c) => c.tasks).filter((t) => t.action?.kind === 'start')).toHaveLength(1)
  })
})

describe('adding minutes to a clock', () => {
  it('gives the time of a recheck, and wraps at midnight', () => {
    expect(plusMinutes('07:45', 10)).toBe('07:55')
    expect(plusMinutes('07:45', 5)).toBe('07:50')
    expect(plusMinutes('23:55', 10)).toBe('00:05')
  })
})
