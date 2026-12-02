import type { ReactNode } from 'react'
import { chapterOf, nextTask } from '../../chapters/content'
import { isTodo, type Happened } from '../../happened'
import type { Visual } from '../../happened/visuals'
import { formatRoute } from '../../lib/route'
import type { FileTarget } from '../files/FilesTab'
import { WhatHappened } from './WhatHappened'

/** The next exercise of the same group, or the start of the next chapter, as a line to say and where it goes. */
function nextOf(chapter: number, task: number): { what: string; text: string; href: string } | null {
  const next = nextTask(chapter, task)
  if (!next) return null
  const href = formatRoute({ view: 'chapter', ...next })
  if (next.chapter === chapter) return { what: 'Next exercise', text: chapterOf(chapter).tasks[next.task - 1]!.title, href }
  const after = chapterOf(next.chapter)
  return { what: 'Next chapter', text: `Chapter ${after.n}, ${after.name}`, href }
}

/** The key learning of a task: one line, with the label the deck's slides carry. */
function KeyLearning({ text }: { text: string }) {
  return (
    <p className="task-learn">
      <span className="eyebrow">Key learning<span className="sr-only">: </span></span>
      <span>{text}</span>
    </p>
  )
}

interface Props {
  chapter: number
  task: number
  /** A task Claude Code does: the block is called Result, and the cards under the picture are folded away. */
  concise?: boolean
  happened: Happened
  visual: Visual | null
  /** What a person reads for this task besides the result: the guard's log, the path report, the judge's marks, the handover note. */
  extra: ReactNode
  onOpenFile: (target: FileTarget) => void
}

/**
 * LEARNING OUTPUT: what happened, what a person reads for the task, and then what it taught and where to go next. While the task still says what to press
 * first, the card shows only that hint: the key learning and the way on wait for a result.
 */
export function LearningOutput({ chapter, task, concise, happened, visual, extra, onOpenFile }: Props) {
  const learn = chapterOf(chapter).tasks[task - 1]?.learn
  const next = nextOf(chapter, task)
  const result = !isTodo(happened)
  return (
    <section className="output" aria-label="Learning output">
      {!concise && <h2 className="eyebrow">Learning output</h2>}
      <WhatHappened happened={happened} visual={visual} concise={concise} onOpenFile={onOpenFile} />
      {extra}
      {result && learn && <KeyLearning text={learn} />}
      {result && next && <p className="next-bar">{next.what}: <a href={next.href}>{next.text}</a></p>}
    </section>
  )
}
