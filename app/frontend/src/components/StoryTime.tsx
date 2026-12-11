import { formatUtc } from '@shared/lib/format'

const STORY = "on the story's clock"

/**
 * When a record was made, said one way wherever a record has a time. The real time leads, because it is the time. The time of the story (07:54) is
 * said after it, as the story's, because the practice story has a clock of its own. A record with only the story's time says that, and says whose it is.
 */
export function StoryTime({ story, at }: { story?: string | null; at?: string | null }) {
  const real = at ? formatUtc(at) : ''
  if (!real) return story ? <><time className="num">{story}</time> {STORY}</> : <>time not recorded</>
  return (
    <>
      <time className="num" dateTime={at ?? undefined}>{real}</time>
      {story && <span className="dim"> (<time className="num">{story}</time> {STORY})</span>}
    </>
  )
}
