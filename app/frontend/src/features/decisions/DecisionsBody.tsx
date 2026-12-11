import { FreshnessLine } from '../../components/FreshnessLine'
import { LooseProblems } from '../../components/LooseProblems'
import { isEmptyRecord, learningWords } from './decisionsSentence'
import { DraftsPart } from './DraftsPart'
import { ExplanationsPart } from './ExplanationsPart'
import { HoldsPart } from './HoldsPart'
import { MemoryPart } from './MemoryPart'
import { NotesPart } from './NotesPart'
import { NothingOnFile } from './NothingOnFile'
import type { Feedback } from './types'

/** The parts the screen shows in the place where a part that could not be read says so. A problem about any other part is said at the top. */
const PLACED = ['drafts', 'explanations', 'hold_or_trade', 'notes', 'memory']

/**
 * The audit trail: every decision on a draft, every answer to an explanation, every hold or trade and every note, each list newest first as the server
 * keeps it, then the memory a person approved. One line says what the decisions became. What the server could not read is said where it would have
 * been, in its own sentence, and never as an empty list. A day with nothing on file says why, in the server's words for the agents.
 */
export function DecisionsBody({ feedback }: { feedback: Feedback }) {
  return (
    <>
      <FreshnessLine />
      <LooseProblems problems={feedback.problems} shown={PLACED} />
      <p className="dx-note">{learningWords(feedback.learning)}</p>
      {isEmptyRecord(feedback) && <NothingOnFile />}
      <DraftsPart feedback={feedback} />
      <ExplanationsPart feedback={feedback} />
      <HoldsPart feedback={feedback} />
      <NotesPart feedback={feedback} />
      <MemoryPart feedback={feedback} />
    </>
  )
}
