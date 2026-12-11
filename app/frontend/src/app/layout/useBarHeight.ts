import { useLayoutEffect, type RefObject } from 'react'

const PROPERTY = '--bar-height'

/**
 * Keeps the height of the bar in `--bar-height`, as the bar is now: it grows when the window narrows and its tabs wrap. What the page scrolls to (the
 * screen a person moves to) is left that much room, so that its title is not under the bar. The height is taken away when the page is gone.
 */
export function useBarHeight(bar: RefObject<HTMLElement | null>): void {
  useLayoutEffect(() => {
    const element = bar.current
    if (element === null) return undefined
    const root = document.documentElement
    const measure = (): void => root.style.setProperty(PROPERTY, `${element.getBoundingClientRect().height}px`)
    measure()
    const watching = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(measure)
    watching?.observe(element)
    return () => {
      watching?.disconnect()
      root.style.removeProperty(PROPERTY)
    }
  }, [bar])
}
