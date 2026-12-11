import { JudgeNote } from './JudgeNote'
import { DRAFT_EXAMPLE, JUDGE_EXAMPLE, MARKS_EXAMPLE } from './judgeExample'

/** Copy this: what the AI judge marked on a draft: the questions it did not pass, and that it is advice only. Its marks count for the text it read. */
export function JudgeNoteSample() {
  return <JudgeNote marks={MARKS_EXAMPLE} judge={JUDGE_EXAMPLE} draft={DRAFT_EXAMPLE} />
}
