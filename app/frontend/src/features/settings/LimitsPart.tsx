import { Button } from '@shared/ui/ui'
import { useState } from 'react'
import { Modal } from '../../components/Modal'
import { RecordPart } from '../../components/RecordPart'
import { StoryTime } from '../../components/StoryTime'
import type { Problem } from '../../lib/problems'
import { failed } from '../tools/toolWords'
import { LimitChangeForm } from './LimitChangeForm'
import { NOT_SET, valueWords } from './limitWords'
import type { Limit } from './types'
import { useLimitChange, type SetLimit } from './useLimitChange'

/**
 * The limits the desk owns, one row each: the value as the file holds it, who set it, when and why, and **Set**, which opens the two-step form for that
 * limit alone. The part holds the one change, so that what the server answers is said here whether or not the form is still open: what it set stays under
 * the title, and a refusal that came after the form was closed is said in the part, because no form is left to say it.
 */
export function LimitsPart({ limits, problems }: { limits: readonly Limit[] | null; problems: readonly Problem[] }) {
  const change = useLimitChange()
  const [setting, setSetting] = useState<Limit | null>(null)

  // What was refused is said once, where the person is looking: beside the field while the form is open, and in the part once it is not.
  const forgetRefusal = () => {
    if (change.isError) change.reset()
  }
  const open = (limit: Limit) => {
    forgetRefusal()
    setSetting(limit)
  }
  const close = () => {
    forgetRefusal()
    setSetting(null)
  }
  const send = (set: SetLimit) => change.mutate(set, {
    // The form closes when the limit is set, unless the person has moved on to another limit in the meantime.
    onSuccess: () => setSetting((now) => (now?.key === set.limit.key ? null : now)),
  })

  const saidSet = change.isSuccess ? `Set: ${change.data.label} is now ${valueWords(change.data)}, under ${change.data.set_by}.` : ''
  const lateRefusal = change.isError && setting === null
    ? `${change.variables.limit.label} was not set. ${failed(change.error).text}`
    : null
  return (
    <>
      <RecordPart<Limit>
        title="The limits"
        part="limits"
        rows={limits}
        none="The server listed no limit."
        problems={problems}
        note={(
          <>
            Each limit as the file that holds it says. <span className="dx-saved" role="status">{saidSet}</span>
            {lateRefusal !== null && <span className="dx-limit-refused" role="alert">{lateRefusal}</span>}
          </>
        )}
        keyOf={(limit) => limit.key}
        opens={{ title: (limit) => limit.label }}
        columns={[
          { head: 'Limit', names: true, cell: (limit) => limit.label },
          { head: 'Value', figure: true, cell: (limit) => (limit.value === null ? NOT_SET : valueWords(limit)) },
          { head: 'Set by', cell: (limit) => limit.set_by || 'Not recorded' },
          { head: 'When', cell: (limit) => <StoryTime story={limit.story_at} at={limit.set_at} /> },
          { head: 'Why', cell: (limit) => limit.why || 'Not recorded' },
          { head: 'Change', panel: false, cell: (limit) => <Button small aria-label={`Set ${limit.label}`} onClick={() => open(limit)}>Set</Button> },
        ]}
      />
      <Modal open={setting !== null} onClose={close} title={setting === null ? 'Set a limit' : `Set: ${setting.label}`}>
        {setting !== null && <LimitChangeForm limit={setting} change={change} send={send} onClose={close} />}
      </Modal>
    </>
  )
}
