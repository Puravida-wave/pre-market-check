import type { StepWho } from '../api/pipeline'
import { WHO_WORD } from '../lib/stepWords'
import './whoMark.css'

/**
 * Who does something, as one mark on every screen alike: Code in a solid outline, AI in a dashed one, a Person in a solid round one. The mark is a word
 * and a shape, never a colour alone. With a number it is a step's own mark, the number in that shape and the word read out after it.
 */
export function WhoMark({ who, n }: { who: StepWho; n?: number }) {
  if (n === undefined) return <span className="dx-whomark" data-who={who}>{WHO_WORD[who]}</span>
  return (
    <span className="dx-stepmark" data-who={who}>
      {n}<span className="sr-only"> {WHO_WORD[who]}</span>
    </span>
  )
}
