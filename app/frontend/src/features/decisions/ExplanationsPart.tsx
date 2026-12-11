import { NOT_RECORDED } from '../../components/NotRecorded'
import { RecordPart } from '../../components/RecordPart'
import { Said } from '../../components/Said'
import { byColumn, decisionColumn, whenColumn, wordsColumn } from './recordColumns'
import type { Feedback, FeedbackExplanation } from './types'

/** A state's name as the server gave it, in words: `missing_evidence` is "Missing evidence". */
const stateName = (state: string): string => {
  const words = state.replace(/_/g, ' ')
  return `${words.charAt(0).toUpperCase()}${words.slice(1)}`
}

/** The item, with the finding it belongs to when there is one; null when the record names no item. */
const itemWords = (one: FeedbackExplanation): string | null => {
  if (one.item_id === null) return null
  return one.finding_id === null ? one.item_id : `${one.item_id} (finding ${one.finding_id})`
}

/**
 * Every answer to an explanation of the agents, newest first: the item, the record's own word (confirmed or refused), the state code gave it, who and
 * when, their exact words, and whether it still covers the explanation.
 */
export function ExplanationsPart({ feedback }: { feedback: Feedback }) {
  return (
    <RecordPart<FeedbackExplanation>
      title="Answers to explanations"
      part="explanations"
      rows={feedback.explanations}
      none="No answer to an explanation is on record."
      problems={feedback.problems}
      keyOf={(one) => `${one.item_id}:${one.at}`}
      opens={{ title: (one) => itemWords(one) ?? NOT_RECORDED }}
      columns={[
        { head: 'Item', names: true, cell: (one) => <Said words={itemWords(one)} /> },
        decisionColumn,
        { head: 'Code said', cell: (one) => <Said words={one.engine_state === null ? null : stateName(one.engine_state)} /> },
        byColumn,
        whenColumn,
        wordsColumn,
        { head: 'Still covers it', cell: (one) => (one.current ? 'Yes' : 'No: the explanation changed after it') },
      ]}
    />
  )
}
