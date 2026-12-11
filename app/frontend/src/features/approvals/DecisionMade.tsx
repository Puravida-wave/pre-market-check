import { StoryTime } from '../../components/StoryTime'
import { WhoSaid } from '../../components/WhoSaid'

interface DecisionMadeProps {
  verb: string
  by: string
  role: string | null | undefined
  story: string | null | undefined
  at: string | null | undefined
  note: string | null | undefined
}

/** What a person decided on a waiting card, said once: "Approved by <name>, <role>, <when>." and the note they left, if any. */
export function DecisionMade({ verb, by, role, story, at, note }: DecisionMadeProps) {
  return (
    <>
      {verb} by <WhoSaid by={by} role={role} />, <StoryTime story={story} at={at} />.{note ? ` Note: ${note}` : ''}
    </>
  )
}
