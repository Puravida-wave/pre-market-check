import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../shared/api'
import { plainMessage } from '../shared/api/errors'
import type { Meta } from '../shared/api/types'
import { clockLabel, opensOf } from '../shared/lib/clock'
import { CHAPTERS, chapterOf, clockOf, judgedAt } from './chapters/content'
import { Dialog, ErrorState, Skeleton } from '../shared/ui/ui'
import { ChapterView, type Reloaders } from './features/chapter/ChapterView'
import { FilesTab, type FileTarget } from './features/files/FilesTab'
import { BoardView } from './features/board/BoardView'
import { ControlsPanel } from './features/controls/ControlsPanel'
import { SourceDrawer } from './features/files/SourceDrawer'
import { decisionsKey } from './features/review/waiting'
import { SystemView } from './features/run/SystemView'
import { PracticeRail } from './features/shell/PracticeRail'
import { systemStatus } from '../shared/lib/systemStatus'
import { PracticeBar } from './features/shell/PracticeBar'
import { HELPER_NAMES, helperPath, type HelperFile } from './happened/chapter4'
import { TodayView } from './features/today/TodayView'
import type { Facts } from './happened'
import { longDate } from '../shared/lib/format'
import { navigate, useRoute } from './lib/route'
import { useAsync } from '../shared/hooks/useAsync'
import { startLive, stopLive, useActivity, useLive, useRun, watchRun } from './state/live'
import { rolesOf, takeDesk, useDesk } from './state/desk'
import { sessionStore, useSession } from './state/session'

function useMeta() {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => {
    setError(null)
    api.meta().then(setMeta, (e: unknown) => setError(plainMessage(e)))
  }, [])
  useEffect(load, [load])
  // Reads the facts again after a save changed them, such as the job card: a failure keeps what the page has.
  const refresh = useCallback(() => { api.meta().then(setMeta, () => undefined) }, [])
  return { meta, error, retry: load, refresh }
}

/** Reads again when what they show may have changed: another run, another chapter, or the page coming back into view. Not at the start. */
function useReloadOn(reloads: (() => void)[], deps: readonly unknown[]): void {
  const first = useRef(true)
  const reloadAll = useRef(reloads)
  reloadAll.current = reloads
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    reloadAll.current.forEach((reload) => reload())
  }, deps)
  useEffect(() => {
    const again = () => reloadAll.current.forEach((reload) => reload())
    window.addEventListener('focus', again)
    return () => window.removeEventListener('focus', again)
  }, [])
}

export function App() {
  const { meta, error, retry, refresh } = useMeta()
  const route = useRoute()
  const day = meta?.practice_day ?? ''
  // The chapters and the system page show the run judged at the time they are about: the morning's 07:45, and 14:15 for the later run. The daily view and the board show the latest.
  const at = route.view === 'chapter' ? judgedAt(route.chapter, route.task, meta?.clock_utc ?? null) : route.view === 'system' ? meta?.clock_utc ?? null : null
  const latest = useLive((s) => s.runs[day] ?? null)
  const slot = useRun(day, at)
  const run = slot?.data ?? null
  const agent = useLive((s) => s.agent)
  const activity = useActivity((s) => s.events)
  const handover = useSession((s) => s.handover)
  const ready = useSession((s) => s.ready)
  const deskState = useDesk((s) => s)
  const desk = useMemo(() => ({ me: deskState.me, roles: rolesOf(deskState.desk) }), [deskState])
  const settings = useAsync(() => api.settings(), [])
  const schedule = useAsync(() => api.schedule(), [])
  const today = useAsync(() => api.today(), [])
  const places = useAsync(() => api.start(), [])
  const answerKey = useAsync(() => api.answerKey(day), [day], day !== '')
  // The four helpers' files are read where chapter 4 shows them: a file the server would not give is shown as not read.
  const helpers = useAsync<HelperFile[]>(
    () => Promise.all(HELPER_NAMES.map(async (name) => ({ name, lines: await api.source(helperPath(name)).then((s) => s.lines, () => null) }))),
    [],
    route.view === 'chapter' && route.chapter === 4,
  )
  const [files, setFiles] = useState<{ open: boolean; target: FileTarget | null }>({ open: false, target: null })

  // The live stream is opened once, when the facts have arrived. A new copy of the facts must not restart it.
  const metaReady = meta !== null
  useEffect(() => {
    if (!metaReady) return
    startLive()
    return stopLive
  }, [metaReady])
  useEffect(() => (day ? watchRun(day, at) : undefined), [day, at])
  // Who is at the desk, asked once: a server that has no desk yet leaves the page as it was.
  useEffect(() => {
    if (!metaReady) return
    api.desk().then(takeDesk, () => undefined)
  }, [metaReady])
  // Whether this machine is ready, asked once when the page opens, so that chapter 1 can say when the set up is not finished.
  useEffect(() => {
    if (!metaReady) return
    api.ready().then((found) => sessionStore.patch({ ready: found }), () => undefined)
  }, [metaReady])

  const runId = latest?.data?.run?.run_id ?? null
  const place = route.view === 'chapter' ? route.chapter : route.view
  useReloadOn([helpers.reload, settings.reload, schedule.reload, today.reload, answerKey.reload], [runId, place, agent?.running])

  // What waits for a person changes when one decides a draft or confirms an explanation, from here or from the command line: read it again.
  const waitingKey = decisionsKey(latest?.data ?? null)
  const seenKey = useRef(waitingKey)
  useEffect(() => {
    if (seenKey.current === waitingKey) return
    seenKey.current = waitingKey
    today.reload()
  }, [waitingKey, today.reload])

  useEffect(() => {
    document.title = `${route.view === 'chapter' ? chapterOf(route.chapter).name : route.view === 'today' ? 'Waiting for you' : route.view === 'board' ? 'The board' : 'The system'} · Pre-market agent`
  }, [route])

  const reload: Reloaders = useMemo(() => ({ settings: settings.reload, answerKey: answerKey.reload, schedule: schedule.reload, meta: refresh }), [settings.reload, answerKey.reload, schedule.reload, refresh])
  const [controls, setControls] = useState(false)
  const [source, setSource] = useState<FileTarget | null>(null)   // the file of a citation, in a drawer
  const openFile = (target: FileTarget) => setSource(target)

  const facts: Facts | null = useMemo(() => {
    if (!meta) return null
    return {
      day, run, clock: meta.clock_utc, taskClock: route.view === 'chapter' ? clockOf(chapterOf(route.chapter), route.task) : meta.clock_utc ?? CHAPTERS[0]!.clock,
      settings: settings.data, helpers: helpers.data, ready, desk, activity, agent, card: meta.card, handover, answerKey: answerKey.data, schedule: schedule.data,
    }
  }, [meta, day, run, route, settings.data, helpers.data, ready, desk, activity, agent, handover, answerKey.data, schedule.data])

  if (error) {
    return (
      <div className="boot">
        <ErrorState title="The app could not start" message={error} onRetry={retry} />
        <p className="hint">The app needs its local server. Start it with <code>./pm app</code>, then reload this page.</p>
      </div>
    )
  }
  const scenario = meta?.scenarios.find((s) => s.name === day)
  if (!meta || !facts || !scenario) {
    return (
      <div className="boot" aria-busy="true">
        <h1>Pre-market agent</h1>
        {meta ? <p>The server has no practice morning ({meta.practice_day}). Ask the facilitator to set the workshop up, then reload.</p> : <Skeleton lines={4} height={18} />}
      </div>
    )
  }

  const pillClock = facts.taskClock
  const waiting = today.data?.waiting ?? null
  const subtitle = ['Practice morning', longDate(scenario.trading_date), 'from the sample data'].filter(Boolean).join(' · ')

  return (
    <div className="app">
      <PracticeBar route={route} places={places.data} subtitle={subtitle} status={systemStatus(schedule.data)} clock={pillClock ? [pillClock, clockLabel(pillClock, opensOf(run?.markets ?? []))].filter(Boolean).join(' · ') : ''} waiting={waiting} onFiles={() => setFiles({ open: true, target: null })} onControls={() => setControls(true)} />
      <div className="body">
        <PracticeRail route={route} />
        <main className="main">
          <div className="main-scroll">
            {route.view === 'today' && <TodayView day={day} slot={latest} today={today.data} schedule={schedule.data} agent={agent} />}
            {route.view === 'board' && <BoardView day={day} onOpenFile={openFile} />}
            {route.view === 'system' && <SystemView day={day} slot={slot} workflow={meta.workflow} fileCount={scenario.csv_files} agent={agent} onReview={() => navigate({ view: 'today' })} onOpenFile={openFile} inlineCanvas focusStep={route.step} dayClock={meta.clock_utc} />}
            {route.view === 'chapter' && (
              <ChapterView chapter={route.chapter} task={route.task} facts={facts} slot={slot} meta={meta} agent={agent} reload={reload} onOpenFile={openFile} onReview={() => navigate({ view: 'today' })} />
            )}
          </div>
        </main>
      </div>
      <ControlsPanel open={controls} onClose={() => setControls(false)} />
      <SourceDrawer scenario={day} target={source} onClose={() => setSource(null)} onOpenInFiles={(target) => { setSource(null); setFiles({ open: true, target }) }} />
      <Dialog open={files.open} onClose={() => setFiles({ open: false, target: null })} title="Files" full>
        <FilesTab scenario={day} practice target={files.target} />
      </Dialog>
    </div>
  )
}
