import { Button } from '@shared/ui/ui'
import { useState } from 'react'
import { DataTable } from '../../components/DataTable'
import { Modal } from '../../components/Modal'
import { Part } from '../../components/Part'
import { Unread } from '../../components/Unread'
import { couldNotRead } from '../../lib/problems'
import { ToolProgress } from '../tools/ToolProgress'
import type { Evals } from './queries'
import { ScoreRun } from './ScoreRun'
import { StartTool } from './StartTool'

type ScoreLine = NonNullable<Evals['score']>['lines'][number]

/**
 * This day's score against the answers written first, line by line and never blended, with the server's sentence for which run it is of (and first,
 * when it is of an earlier run than the one on record, that it is). A day not scored yet is said once, in the screen's first sentence. The scorecard
 * opens whole, as the scorer wrote it. A score the server could not read says so, and is never "not scored yet".
 */
export function ScorePart({ evals }: { evals: Evals }) {
  const [card, setCard] = useState(false)
  const { score, problems } = evals
  return (
    <Part title="Score">
      {score === null && couldNotRead('score', problems) && <Unread part="score" problems={problems} />}
      {score !== null && <ScoreRun score={score} />}
      {score !== null && score.lines.length === 0 && <p className="dx-none">The score holds no line.</p>}
      {score !== null && score.lines.length > 0 && (
        <DataTable<ScoreLine>
          rows={score.lines}
          keyOf={(line) => line.label}
          opens={{ title: (line) => line.label }}
          columns={[
            { head: 'Line', names: true, cell: (line) => line.label },
            { head: 'Got', figure: true, cell: (line) => line.got },
            { head: 'Of', figure: true, cell: (line) => line.of },
          ]}
        />
      )}
      <p className="dx-actions">
        <StartTool tool="score" action="Score this day">
          The code scores this day&apos;s run against its answer key, as ./pm score does: line by line, and never blended into one number. No AI and no cost.
        </StartTool>
        {score !== null && <Button onClick={() => setCard(true)}>Open the scorecard</Button>}
      </p>
      <ToolProgress tools={['score']} />
      <Modal open={card} onClose={() => setCard(false)} title="The scorecard">
        {score !== null && <pre className="ev-pre">{score.text}</pre>}
      </Modal>
    </Part>
  )
}
