import type { RefObject } from 'react'
import { Button } from '@shared/ui/ui'

/** The first stop of the keyboard: jumps past the bar to the screen. A button and not a link, because the page's address says which screen is open. */
export function SkipButton({ target }: { target: RefObject<HTMLElement | null> }) {
  return <Button className="dx-skip" onClick={() => target.current?.focus()}>Skip to the screen</Button>
}
