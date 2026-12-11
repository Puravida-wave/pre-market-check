import { useContext, useState, type ReactNode } from 'react'
import { controlOf, nextTask, stepsOf, tasksOf, type Chapter } from '../../chapters/content'
import { Button } from '../../../shared/ui/ui'
import { Glossed } from '../../../shared/components/Term'
import { chapterStart, formatRoute } from '../../lib/route'
import { useDesk } from '../../state/desk'
import { PanelContext } from '../terminal/PanelContext'
import { ActionButton } from './ActionButton'
import { AskClaude } from './AskClaude'
import { PromptBox } from './PromptBox'

const hrefOf = (chapter: Chapter, task: number): string => formatRoute({ view: 'chapter', chapter: chapter.n, task })

/**
 * The one line above the title: where this exercise is among the Try now exercises and how long it takes, with a small numbered link to each, and a quiet
 * link to the Try later exercises. A Try later exercise says so, and has a way back to the exercises. Step 0 says Step, not Exercise, and has no groups.
 */
function ExerciseLine({ chapter, task }: { chapter: Chapter; task: number }) {
  const [later, setLater] = useState(false)
  const t = chapter.tasks[task - 1]!
  const now = tasksOf(chapter, 'now')
  const optional = tasksOf(chapter, 'later')
  const word = chapter.n === 0 ? 'Step' : 'Exercise'
  const place = now.findIndex((e) => e.number === task) + 1
  const text = t.group === 'now' ? `${word} ${place} of ${now.length} · ${t.minutes} min${t.section ? ` · ${t.section}` : ''}` : 'Try later · optional'
  return (
    <div className="exercise-bar">
      <p className="exercise-line">{text}</p>
      {t.group === 'now' ? (
        <nav aria-label={`${word}s of this chapter`}>
          <ol className="ex-links">
            {now.map((e, i) => (
              <li key={e.number}>
                <a href={hrefOf(chapter, e.number)} aria-current={e.number === task ? 'step' : undefined} aria-label={`${word} ${i + 1} of ${now.length}: ${e.task.title}`}>{i + 1}</a>
              </li>
            ))}
          </ol>
        </nav>
      ) : (
        <a className="quiet-link" href={formatRoute(chapterStart(chapter.n))}>Back to the exercises</a>
      )}
      {t.group === 'now' && optional.length > 0 && (
        <button type="button" className="quiet-link" aria-expanded={later} aria-controls="later-list" onClick={() => setLater(!later)}>Try later: {optional.length} more</button>
      )}
      {later && (
        <ul className="later-list" id="later-list" aria-label="Try later exercises">
          {optional.map((e) => <li key={e.number}><a href={hrefOf(chapter, e.number)}>{e.task.label}: {e.task.title}</a></li>)}
        </ul>
      )}
    </div>
  )
}

/** A task for people who code: marked so, and a way past it for someone who said at step 0 that they do not. */
function IfYouCode({ chapter, task }: { chapter: Chapter; task: number }) {
  const codes = useDesk((s) => s.me?.codes)
  const after = nextTask(chapter.n, task)
  const next = after ? formatRoute({ view: 'chapter', ...after }) : null
  return (
    <p className="if-you-code" data-skip={codes === false || undefined}>
      <b>If you code.</b> {codes === false ? <>You said you do not code, so you can skip this task.{next && <> <a href={next}>Skip to the next task</a>.</>}</> : 'Skip it if you do not code.'}
    </p>
  )
}

interface Props {
  chapter: Chapter
  task: number
  day: string
  /** The form of the task, when its control is a form: the page builds it, because it needs the facts the page holds. */
  form: ReactNode
  /** A line the page has to say before the task is done, such as that the run it reads is not there yet. It sits under the lead line, above the control. */
  notice?: ReactNode
}

/**
 * EXERCISE: what to do, in one card. The title, the body as one lead line, the steps worked out from the task, and the one control of the task: its
 * button, its form, or its prompt with a button that opens Claude Code.
 */
export function ExerciseCard({ chapter, task, day, form, notice }: Props) {
  const t = chapter.tasks[task - 1]!
  const control = controlOf(t)
  const panel = useContext(PanelContext)
  const opensClaude = control?.kind === 'prompt' || (control?.kind === 'form' && control.form.kind === 'claude-status')
  return (
    <section className="exercise" aria-label="Exercise">
      <h2 className="eyebrow">Exercise</h2>
      <ExerciseLine key={`line-${chapter.n}.${task}`} chapter={chapter} task={task} />
      <h3 className="task-title">{t.title}</h3>
      <p className="task-body"><Glossed text={t.body} /></p>
      {notice}
      {!t.ask && <ol className="steps" aria-label="Steps">{stepsOf(t).map((s) => <li key={s}>{s}</li>)}</ol>}
      {t.ifYouCode && <IfYouCode chapter={chapter} task={task} />}
      {t.ask && <AskClaude key={`ask-${chapter.n}.${task}`} chapter={chapter.n} task={task} text={t.ask} guess={t.guess} action={t.action} day={day} />}
      {!t.ask && control?.kind === 'action' && <ActionButton key={`action-${chapter.n}.${task}`} action={control.action} day={day} />}
      {control?.kind === 'form' && form}
      {control?.kind === 'prompt' && <PromptBox prompt={control.prompt} />}
      {opensClaude && <div><Button small icon="code" onClick={panel.show}>Open the terminal</Button></div>}
    </section>
  )
}
