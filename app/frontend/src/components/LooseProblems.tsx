import { keyedTexts } from '../lib/rowKeys'
import { partWords, unplaced, type Problem } from '../lib/problems'
import './unread.css'

/**
 * What the server could not read, for a part no place on the screen shows. It is said at the top with the part named, in the server's own sentence, so
 * that it is not lost. `shown` is the parts the screen says in their own place.
 */
export function LooseProblems({ problems, shown }: { problems: readonly Problem[]; shown: readonly string[] }) {
  const loose = unplaced(problems, shown)
  if (loose.length === 0) return null
  return (
    <ul className="dx-unread" aria-label="What could not be read">
      {keyedTexts(loose.map((problem) => `${partWords(problem.part)}: ${problem.sentence}`)).map(({ key, text }) => (
        <li key={key} className="dx-none">{text}</li>
      ))}
    </ul>
  )
}
