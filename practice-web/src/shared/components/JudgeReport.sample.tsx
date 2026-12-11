import { JudgeReport } from './JudgeReport'
import { DRAFT_EXAMPLE, JUDGE_EXAMPLE } from './judgeExample'

/** Copy this: what the AI grader said about each draft, one question at a time, with how far it can be trusted. */
export function JudgeReportSample() {
  return <JudgeReport judge={JUDGE_EXAMPLE} drafts={[DRAFT_EXAMPLE]} />
}
