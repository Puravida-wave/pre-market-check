import { JudgeReport } from '@shared/components/JudgeReport'
import { Button } from '@shared/ui/ui'
import { useState } from 'react'
import { Modal } from '../../components/Modal'
import { Part } from '../../components/Part'
import { Unread } from '../../components/Unread'
import { couldNotRead } from '../../lib/problems'
import { LabelsLine } from './LabelsLine'
import type { Evals } from './queries'

/**
 * The AI grader's marks, shown when a person ran ./pm judge: they are advice, and never hold a finding. The marks open whole; where a person
 * disagreed with a mark is listed under them.
 */
export function GraderPart({ evals }: { evals: Evals }) {
  const [open, setOpen] = useState(false)
  const { judge, problems, day } = evals
  return (
    <Part title="The AI grader's marks" note="Advice from the AI grader. It never holds a finding.">
      {judge === null && couldNotRead('judge', problems) && <Unread part="judge" problems={problems} />}
      {judge === null && !couldNotRead('judge', problems) && <p className="dx-none">The AI grader has not marked this day.</p>}
      {judge !== null && (
        <>
          <LabelsLine labels={judge.labels} day={day} />
          <p className="dx-actions">
            <Button onClick={() => setOpen(true)}>Open the grader&apos;s marks</Button>
          </p>
          <Modal open={open} onClose={() => setOpen(false)} title="The AI grader's marks" side>
            {/* GET /evals carries no drafts, so a draft changed after grading is not marked as an earlier version here. */}
            <JudgeReport judge={judge} drafts={[]} />
          </Modal>
        </>
      )}
    </Part>
  )
}
