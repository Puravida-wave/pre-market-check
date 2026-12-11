import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { AgentStatus, Meta, Ready, RunState } from '../../../shared/api/types'
import { chapterOf, controlOf, stepsOf, supportPrompts, type Task } from '../../chapters/content'
import { Disclosure } from '../../../shared/ui/ui'
import { happenedFor, textOf, type Facts, type Happened } from '../../happened'
import { isReady } from '../../happened/chapter0'
import { isScored } from '../../happened/chapter7'
import { runGap } from '../../happened/runGap'
import { trailFor } from '../../happened/trail'
import { visualFor } from '../../happened/visuals'
import { entriesIn } from '../../../shared/lib/glossary'
import { chapterStart, formatRoute } from '../../lib/route'
import { earned } from '../../progress/built'
import { useActivity, type RunSlot } from '../../state/live'
import { PathReport } from '../../../shared/components/PathReport'
import { HandoverNote } from './HandoverNote'
import { JudgeReport } from '../../../shared/components/JudgeReport'
import type { FileTarget } from '../files/FilesTab'
import { UnderTheHood } from '../hood/UnderTheHood'
import { buildPipeline } from '../pipeline/model'
import { PipelineStrip } from '../pipeline/PipelineStrip'
import { Drafts } from '../review/Drafts'
import { ActivityLog } from '../run/ActivityLog'
import { SystemView } from '../run/SystemView'
import { PanelContext } from '../terminal/PanelContext'
import { AgentTrail } from './AgentTrail'
import { BuiltSoFar } from './BuiltSoFar'
import { ExerciseCard } from './ExerciseCard'
import { AgentsAtWork } from './AgentsAtWork'
import { isRun } from './calls'
import { useSince } from './since'
import { useKeepHandover } from './useHandover'
import { WhatRan } from './WhatRan'
import { AnswersForm } from './forms/AnswersForm'
import { DeskForm } from './forms/DeskForm'
import { LimitForm } from './forms/LimitForm'
import { NoteForm } from './forms/NoteForm'
import { RecheckForm } from './forms/RecheckForm'
import { ScheduleForm } from './forms/ScheduleForm'
import { ClaudeLiveStatus, ReadySummary } from './forms/SetupForms'
import { LearningOutput } from './LearningOutput'
import { RunNeeded } from './RunNeeded'
import { Supports, type SupportId } from './Supports'

/** What a form saves changes what other screens show: it asks them to read it again. */
export interface Reloaders {
  settings: () => void
  answerKey: () => void
  schedule: () => void
  /** What the server holds of the day and the job card: it changes when a person says who they are. */
  meta: () => void
}

interface Props {
  chapter: number
  task: number
  facts: Facts
  slot: RunSlot | null
  meta: Meta
  agent: AgentStatus | null
  reload: Reloaders
  onOpenFile: (target: FileTarget) => void
  onReview: () => void
}

/** The chapters that show the system's own steps while the full run works. */
const SHOWS_THE_SYSTEM = new Set([4, 5, 6])

/** Chapter 5 is one walk at the guard: what is read after its test counts the calls made since the test was first opened. */
const GUARD_WALK = { chapter: 5, upTo: 3, mark: '5.1' }
const walksTheGuard = (chapter: number, task: number): boolean => chapter === GUARD_WALK.chapter && task <= GUARD_WALK.upTo

/** What an exercise Claude Code, the agents or the judge do says before it was done in this visit: nothing from an earlier session stands in for it. */
function notYet(task: Task, unread: boolean): Happened {
  if (unread) return { todo: 'The log of calls could not be read, so this page cannot tell what has run. Reload the page.' }
  if (task.ask) return { todo: 'Nothing yet. Send the prompt above: the result appears here when Claude has run it.' }
  return { todo: `Nothing yet. Press ${task.action?.label ?? 'the button'} above: the result appears here once it has run.` }
}

/** The machine is ready and the one thing the check minds is that files differ from the workshop's start: the copy has been used, not left unfinished. */
const movedOn = (ready: Ready): boolean => {
  const fixes = ready.checks.filter((c) => c.level === 'fix')
  return fixes.length > 0 && fixes.every((c) => c.key === 'workshop')
}

/** The form of a task: what its one control is, when that is a form. The drafts to decide are the form of the last exercise of chapter 6. */
function formOf(task: Task, props: Props): ReactNode {
  const { facts, reload } = props
  switch (task.form?.kind) {
    case 'note': return <NoteForm id={task.form.id} question={task.form.question} />
    case 'recheck-setting': return <RecheckForm clock={facts.clock ?? '07:45'} onSaved={reload.settings} />
    case 'limit': return <LimitForm onSaved={reload.settings} />
    case 'answers': return <AnswersForm day={facts.day} answerKey={facts.answerKey} owners={props.meta.owners} states={props.meta.states} onSaved={reload.answerKey} />
    case 'schedule': return <ScheduleForm schedule={facts.schedule} onSaved={reload.schedule} />
    case 'claude-status': return <ClaudeLiveStatus />
    case 'ready-summary': return <ReadySummary ready={facts.ready} />
    case 'desk': return <DeskForm onSaved={reload.meta} />
    case 'drafts': return facts.run ? <Drafts drafts={facts.run.drafts} explained={facts.run.explained} scenario={facts.day} judge={facts.run.judge} /> : <p className="hint">The drafts appear when the full run ends.</p>
    default: return null
  }
}

/** What a person reads under What happened for this task: the log, the full report of a check, or the handover. */
function readingOf(chapter: number, task: number, run: RunState | null, props: Props): ReactNode {
  const { facts } = props
  if (chapter === 5 && task === 2) return <ActivityLog />
  if (chapter === 7 && task === 2 && run?.path) return <PathReport path={run.path} />
  if ((chapter === 7 || chapter === 6) && task === 3 && run?.judge) return <JudgeReport judge={run.judge} drafts={run.drafts} />
  if (chapter === 8 && task === 2 && facts.handover) return <HandoverNote handover={facts.handover} />
  return null
}

/**
 * One task of one chapter: the exercise, the supports, and what it taught. Where Claude Code, the agents or the judge do the task, the page leads with
 * that work: the terminal shows from the start, a column of info sits beside it, and the result waits until the work was done in this visit.
 */
export function ChapterView(props: Props) {
  const { chapter, task, facts, slot, meta, agent, onOpenFile, onReview } = props
  const c = chapterOf(chapter)
  const t = c.tasks[task - 1]!
  // An exercise shows only what happened since it was first opened in this visit: an earlier session's run, files and calls are on disk, but they
  // are not this exercise's work.
  const since = useSince(walksTheGuard(chapter, task) ? GUARD_WALK.mark : `${chapter}.${task}`)
  const unread = useActivity((s) => s.status === 'error')
  const starts = t.action?.kind === 'start'
  const mine = useMemo(() => {
    if (since === null) return []
    // What a person saves or decides in the app is on record too, but it is not the exercise being run.
    const after = facts.activity.filter((e) => e.seq > since && e.source !== 'person')
    // The task that starts the agents is made of their run, or of the saved run the app's own code loads in its place. The judge is run by the
    // app's own code.
    if (starts) return after.filter((e) => isRun(e) || e.source === 'engine')
    if (t.live) return after.filter((e) => e.source === 'engine')
    // Every other exercise leaves the agents' run out: it works in the background, in the same log.
    return after.filter((e) => !isRun(e))
  }, [since, facts.activity, starts, t.live])
  // The handover note is read again whenever a call of this exercise wrote it, by Claude Code or by the page's own button.
  useKeepHandover(mine)
  // What the log says of the exercise's own calls: the guard's blocks of chapter 5 are those made since its test was opened, not an earlier session's.
  const exercise: Facts = t.ask || walksTheGuard(chapter, task) ? { ...facts, activity: mine } : facts
  const happened = happenedFor(chapter, task, exercise)
  const trail = trailFor(chapter, task, facts, happened)
  const working = Boolean(agent?.running && agent.scenario === facts.day)
  const [system, setSystem] = useState<boolean | null>(null)
  const [support, setSupport] = useState<SupportId | null>(t.inPanel || t.ask ? 'claude' : null)
  // Another task starts with the supports closed, except where Claude Code is the way in.
  useEffect(() => {
    setSupport(t.inPanel || t.ask ? 'claude' : null)
  }, [chapter, task, t.inPanel, t.ask])
  const panel = useMemo(() => ({ open: support === 'claude', show: () => setSupport('claude') }), [support])
  // A new exercise is read from its title: its column starts at the top, wherever the last one was left. Only the column moves, never the window.
  const view = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const column = view.current?.closest('.main-scroll')
    if (column) column.scrollTop = 0
  }, [chapter, task])
  const ran = mine.length > 0
  // A task with a form or a button of the code shows what is on disk. One that Claude Code, the agents or the judge do shows a result once it was
  // done in this visit, and the agents' own task also while they are working.
  const fresh = t.ask ? ran : t.live ? ran || (starts && working) : true
  // The dictionary is made from the words of this page, only while it is open.
  const words = support === 'dictionary' ? entriesIn([t.title, t.body, t.guess ?? '', t.ask ?? '', ...stepsOf(t), ...textOf(happened)].join('\n')) : []
  const claudePrompts = supportPrompts(t)
  const form = controlOf(t)?.kind === 'form' ? formOf(t, props) : null
  return (
    <PanelContext.Provider value={panel}>
      <div className="chapter-view stack" ref={view} data-lead={t.ask || t.live ? '' : undefined}>
        {chapter === 1 && facts.ready && !isReady(facts.ready) && (movedOn(facts.ready)
          ? <p className="setup-banner" role="status">This copy has moved on from the start: a limit or another file the workshop starts with has changed. To start again, press Reset in the top bar.</p>
          : <p className="setup-banner" role="status">Set up isn't finished: <a href={formatRoute(chapterStart(0))}>go to Step 0</a>.</p>
        )}
        <div className="chapter-main">
        <ExerciseCard chapter={c} task={task} day={facts.day} form={form} notice={t.readsRun ? <RunNeeded gap={runGap(facts)} /> : null} />
        {starts && <AgentsAtWork agent={(mine.some(isRun) || agent?.running) && !(agent?.scenario && agent.scenario !== facts.day) ? agent : null} activity={mine.filter(isRun)} />}
        <Supports
          lead={Boolean(t.ask)}
          open={support}
          onOpen={setSupport}
          prompts={claudePrompts}
          words={words}
          sits={(
            <div className="sits">
              {chapter > 0 && <PipelineStrip model={buildPipeline(chapter, facts.run, meta.workflow, facts.activity, isScored(facts.run, facts.answerKey !== null))} />}
              <BuiltSoFar earned={earned(facts)} />
              <UnderTheHood chapter={chapter} facts={facts} />
              {trail && <AgentTrail steps={trail} />}
              {SHOWS_THE_SYSTEM.has(chapter) && (
                <Disclosure title="The steps the system takes" open={system ?? working} onToggle={setSystem}>
                  <SystemView day={facts.day} slot={slot} workflow={meta.workflow} fileCount={meta.scenarios.find((d) => d.name === facts.day)?.csv_files ?? 0} agent={agent} onReview={onReview} onOpenFile={onOpenFile} />
                </Disclosure>
              )}
            </div>
          )}
        />
        <LearningOutput chapter={chapter} task={task} concise={Boolean(t.ask)} happened={fresh ? happened : notYet(t, unread)} visual={fresh ? visualFor(chapter, task, exercise) : null} extra={fresh ? readingOf(chapter, task, facts.run, props) : null} onOpenFile={onOpenFile} />
        </div>
        {(t.ask || t.live) && (
          <aside className="info-side" aria-label="Info">
            <div className="info-card">
              <h2 className="eyebrow">This chapter</h2>
              <p className="info-step">Chapter {c.n} of 8 · {c.name}</p>
              <p className="hint">{c.title}. {c.minutes} minutes in the session.</p>
            </div>
            <WhatRan run={facts.run} day={facts.day} activity={mine} lead={starts ? 'lead' : 'Claude Code'} unread={unread} onOpenFile={onOpenFile} />
          </aside>
        )}
      </div>
    </PanelContext.Provider>
  )
}
