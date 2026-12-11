import { NOT_RECORDED } from '../../components/NotRecorded'
import { Part } from '../../components/Part'
import { RecordPart } from '../../components/RecordPart'
import { Said } from '../../components/Said'
import { StoryTime } from '../../components/StoryTime'
import { Unread } from '../../components/Unread'
import { MemoryOrigin, originWords } from './MemoryOrigin'
import type { Feedback, MemoryIssue } from './types'

const NOTHING_APPROVED = 'No open issue was approved for this day.'

/**
 * The memory a person approved: the open issues for this day, each with its words, when to check again, who approved it and when, and the row it came
 * from, which opens as it arrived. An example that ships with the repo says it is one.
 */
export function MemoryPart({ feedback }: { feedback: Feedback }) {
  const { memory, problems } = feedback
  if (memory === null) {
    // The server sends no memory for a day that has none, and says so in `problems` when it could not read it.
    const unread = problems.some((problem) => problem.part === 'memory')
    return <Part title="Memory">{unread ? <Unread part="memory" problems={problems} /> : <p className="dx-none">{NOTHING_APPROVED}</p>}</Part>
  }
  return (
    <RecordPart<MemoryIssue>
      title="Memory"
      note={memory.example ? 'These issues are an example that ships with the repo.' : undefined}
      part="memory"
      rows={memory.issues}
      none={NOTHING_APPROVED}
      problems={problems}
      keyOf={(issue) => String(issue.issue_id)}
      opens={{ title: (issue) => issue.text ?? NOT_RECORDED, also: (issue) => [{ label: 'From', words: <Said words={originWords(issue)} /> }] }}
      columns={[
        { head: 'Open issue', names: true, cell: (issue) => <Said words={issue.text} /> },
        { head: 'Check again before', cell: (issue) => <Said words={issue.recheck_before} /> },
        { head: 'Approved by', cell: (issue) => <Said words={issue.approved_by} /> },
        { head: 'When', cell: (issue) => <StoryTime at={issue.approved_at} /> },
        { head: 'From', panel: false, cell: (issue) => <MemoryOrigin day={feedback.day} issue={issue} /> },
      ]}
    />
  )
}
