import { useEffect, useMemo, useState } from 'react'
import type { AgentStatus, Workflow } from '../../../shared/api/types'
import { Button, ErrorState, Notice, Skeleton } from '../../../shared/ui/ui'
import { otherTime } from '../../happened/shared'
import { bringIntoView } from '../../../shared/lib/scroll'
import { type RunSlot, reloadRun } from '../../state/live'
import type { FileTarget } from '../files/FilesTab'
import { useRunChecks } from '../files/practiceRun'
import { AgentLine } from './AgentLine'
import { attention } from './attention'
import { ActivityLog } from './ActivityLog'
import { CanvasOverlay } from './CanvasOverlay'
import { CanvasView } from './CanvasView'
import { EarlierRuns } from '../../../shared/components/EarlierRuns'
import { Timeline } from './Timeline'
import { buildTimeline } from './timelineModel'

/** The time now, ticking every second while `ticking`. */
function useNow(ticking: boolean): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!ticking) return
    setNow(Date.now())
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [ticking])
  return now
}

interface Props {
  day: string
  slot: RunSlot | null
  workflow: Workflow
  fileCount: number
  agent: AgentStatus | null
  onReview: () => void
  onOpenFile: (target: FileTarget) => void
  /** Draw the canvas here, at the top, and not only in its own dialog. */
  inlineCanvas?: boolean
  /** The clock of the morning, "07:45". A run judged at another time, such as 14:15, is said to be one. */
  dayClock?: string | null
  /** A step to open and bring into view: from a click on the pipeline, or from the address. */
  focusStep?: number
}

/** The system at work: what needs a person first, then every step it takes (Code, Agent, Person) as a timeline in the workflow's three phases, the earlier runs and the activity log. */
export function SystemView({ day, slot, workflow, fileCount, agent, onReview, onOpenFile, inlineCanvas = false, focusStep, dayClock = null }: Props) {
  const run = slot?.data ?? null
  const working = Boolean(agent?.running && agent.scenario === day)
  const now = useNow(working)
  const groups = useMemo(() => buildTimeline(run, workflow), [run, workflow])
  const top = attention({ day, run, agent, now })
  const [opened, setOpened] = useState<Record<number, boolean>>({})
  const [canvasOpen, setCanvasOpen] = useState(false)
  const checks = useRunChecks(day)
  const showStep = (n: number) => setOpened((o) => ({ ...o, [n]: true }))

  // A step asked for opens, and comes into view once the run is there to show it.
  const hasRun = run !== null
  useEffect(() => {
    if (focusStep === undefined || !hasRun) return
    setOpened((o) => ({ ...o, [focusStep]: true }))
    requestAnimationFrame(() => bringIntoView(document.getElementById(`step-${focusStep}`)))
  }, [focusStep, hasRun])

  return (
    <div className="stack">
      <p className="tab-note">
        <span>Every step the system takes in the morning, in order. Code does some, the agents some, and people decide before code remembers. Open a step to see what it found.</span>
        <Button small icon="external" onClick={() => setCanvasOpen(true)}>{inlineCanvas ? 'Open the canvas full screen' : 'Open the canvas'}</Button>
      </p>
      {run?.run && <AgentLine agent={run.agent} />}
      {otherTime({ run, clock: dayClock }) && <p className="happened-note" role="status">This is the run of {otherTime({ run, clock: dayClock })}, not of the morning at {dayClock}. Press Run in chapter 1 to see the morning again.</p>}
      {inlineCanvas && (
        <section className="canvas-inline" aria-label="The run as a canvas">
          <CanvasView run={run} workflow={workflow} fileCount={fileCount} selected={focusStep ?? null} onSelect={(n) => { showStep(n); bringIntoView(document.getElementById(`step-${n}`)) }} />
        </section>
      )}
      {slot?.status === 'error' && !run ? (
        <ErrorState title={`The run for ${day} did not load`} message={slot.error ?? ''} onRetry={() => void reloadRun(day)} />
      ) : !slot || (slot.status === 'loading' && !run) ? (
        <Skeleton lines={8} height={18} />
      ) : (
        <>
          <section className="attention" data-tone={top.tone} aria-label="What needs you">
            <p>{top.text}</p>
            {top.action && (
              <Button variant="primary" busy={top.action.id === 'engine' && checks.running} onClick={top.action.id === 'review' ? onReview : () => void checks.run()}>{top.action.label}</Button>
            )}
          </section>
          {checks.error && <Notice tone="danger">{checks.error}</Notice>}
          <div className="tl-bar">
            <h2>This run <span className="tl-day mono">{day}</span></h2>
            <span className="tl-key" aria-hidden="true">
              <span><i className="who-dot" data-who="code" />Code</span>
              <span><i className="who-dot" data-who="agent" />Agents</span>
              <span><i className="who-dot" data-who="person" />Person</span>
            </span>
          </div>
          <Timeline groups={groups} run={run} day={day} opened={opened} onToggle={(n, open) => setOpened((o) => ({ ...o, [n]: open }))} onOpenFile={onOpenFile} onReview={onReview} />
          {run && run.history.length > 0 && <EarlierRuns history={run.history} />}
        </>
      )}
      <ActivityLog />
      <CanvasOverlay open={canvasOpen} run={run} workflow={workflow} fileCount={fileCount} onClose={() => setCanvasOpen(false)} onSelect={(n) => { setCanvasOpen(false); showStep(n) }} />
    </div>
  )
}
