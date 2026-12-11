import { useState } from 'react'
import { api } from '../../../../shared/api'
import type { Schedule } from '../../../../shared/api/types'
import { SCHEDULE_SLOTS } from '../../../chapters/content'
import { Button } from '../../../../shared/ui/ui'
import { validateApprover } from '../../../../shared/lib/validation'
import { useName } from '../../../state/name'
import { NextRuns } from '../../../../shared/components/NextRuns'
import { Field, FormNote, NameField } from '../../../../shared/components/FormParts'
import { useSubmit } from './useSubmit'

const TIME = /^([01]\d|2[0-3]):[0-5]\d$/

/** The time each job runs at: what the schedule already holds, else the workshop's default. */
const startTimes = (schedule: Schedule | null): Record<string, string> =>
  Object.fromEntries(SCHEDULE_SLOTS.map((s) => [s.job, schedule?.jobs.find((j) => j.name === s.job)?.at ?? s.defaultAt]))

/** When the system runs by itself: one time for each market, saved under a name. The next five runs are listed under the form. */
export function ScheduleForm({ schedule, onSaved }: { schedule: Schedule | null; onSaved: () => void }) {
  const [times, setTimes] = useState(() => startTimes(schedule))
  const [by, setBy] = useName()
  const [tried, setTried] = useState(false)
  const { busy, error, saved, submit } = useSubmit()
  const timeProblem = SCHEDULE_SLOTS.some((s) => !TIME.test(times[s.job] ?? '')) ? 'Use a time such as 07:00.' : null
  const problem = timeProblem ?? validateApprover(by)
  const save = () => {
    setTried(true)
    if (problem) return
    void submit(async () => {
      await api.putSchedule({ jobs: SCHEDULE_SLOTS.map((s) => ({ name: s.job, at: times[s.job]!, steps: s.steps })), by: by.trim() })
      onSaved()
      return 'Saved to config/schedule.json. Nothing runs until someone starts ./pm schedule start.'
    })
  }
  return (
    <form className="task-form" onSubmit={(e) => { e.preventDefault(); save() }}>
      {SCHEDULE_SLOTS.map((s) => (
        <Field key={s.job} label={`${s.job} runs at`}>
          {(id) => <input id={id} className="input" type="time" value={times[s.job]} onChange={(e) => setTimes({ ...times, [s.job]: e.target.value })} />}
        </Field>
      ))}
      <NameField value={by} onChange={setBy} invalid={tried && validateApprover(by) !== null} />
      {tried && problem && <p className="error-text" role="alert">{problem}</p>}
      <div><Button variant="primary" busy={busy} onClick={save}>Save when it runs</Button></div>
      <FormNote saved={saved} error={error} />
      {schedule && !schedule.is_example && schedule.next.length > 0 && (
        <div>
          <h3 className="mini-h">The next five runs</h3>
          <NextRuns runs={schedule.next} />
          <p className="hint">Nothing runs until someone starts <code className="mono">./pm schedule start</code>.</p>
        </div>
      )}
    </form>
  )
}
