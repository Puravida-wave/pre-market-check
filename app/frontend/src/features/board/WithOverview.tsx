import type { ReactNode } from 'react'
import { ReadingLine } from '../../components/ReadingLine'
import { useOverview } from './queries'
import type { Overview } from './types'

/**
 * What Today draws from the day's overview: when each market opens, the checks behind it and the clock. While the overview is read, and when it could not
 * be, the words say so in its place, in the server's own sentence, and the rest of the screen stays: the sentence, the line of how fresh the data is, and
 * the button that runs the checks. A day the overview has no run for says so, in the server's words.
 */
export function WithOverview({ children }: { children: (overview: Overview) => ReactNode }) {
  const overview = useOverview()
  if (overview.data?.kind === 'answer') return children(overview.data.answer)
  if (overview.data?.kind === 'no_run') return <p className="dx-none">{overview.data.message}</p>
  return <ReadingLine query={overview} what="the markets and the clock" />
}
