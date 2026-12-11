import { useMorning } from '../../api/morning'
import { ReadingLine } from '../../components/ReadingLine'
import type { FeedbackDraft } from './types'
import './decisions.css'

/** Why the agent's original is not shown, by where the decision stands now (`standing`): the draft as it is now is never passed off as the original. */
const NOT_THE_ORIGINAL: Record<Exclude<FeedbackDraft['standing'], 'current'>, string> = {
  changed: 'The agent changed this draft after the decision: the text it was approved against is not shown here.',
  gone: "The agent's draft is no longer in the run.",
}

/**
 * An approval made with the person's changes, opened: the person's version and the agent's original side by side. The person's version is the record's
 * own (`text`); the agent's original is the draft as the morning holds it, by the draft's name, and only while the decision still covers that text
 * (`standing` is current). Nothing is said of an approval made without changes.
 */
export function EditedVersions({ draft }: { draft: FeedbackDraft }) {
  const morning = useMorning()
  if (!draft.edited) return null
  const original = morning.data?.decide?.drafts.find((one) => one.name === draft.draft)
  return (
    <div className="dx-versions">
      <section aria-label="Your version"><h3 className="mini-h">Your version</h3><pre>{draft.text}</pre></section>
      <section aria-label="The agent's original">
        <h3 className="mini-h">The agent&apos;s original</h3>
        {draft.standing !== 'current' ? <p>{NOT_THE_ORIGINAL[draft.standing]}</p>
          : original === undefined ? <ReadingLine query={morning} what="the agent's original" /> : <pre>{original.text}</pre>}
      </section>
    </div>
  )
}
