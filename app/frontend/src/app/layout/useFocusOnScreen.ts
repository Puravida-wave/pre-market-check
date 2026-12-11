import { useLayoutEffect, useRef, type RefObject } from 'react'

/**
 * When another screen is opened the old one is gone, and with it the control that had the keyboard. Put the keyboard on the main area, so that a person
 * who pressed a link lands on the screen they asked for and hears its name. When the page first opens it is left alone: the keyboard is not taken from
 * where the browser put it.
 *
 * It is done in the commit that puts the screen on the page, before the browser draws it: the router opens a screen in a transition, and an effect that
 * React runs after the commit (`useEffect`) comes a task later, a moment in which the keyboard is on the body and a key pressed goes nowhere.
 */
export function useFocusOnScreen(main: RefObject<HTMLElement | null>, screenId: string): void {
  const before = useRef<string | null>(null)
  useLayoutEffect(() => {
    if (before.current !== null && before.current !== screenId) main.current?.focus()
    before.current = screenId
  }, [main, screenId])
}
