/**
 * Brings an element to the top of the column that scrolls. A plain scrollIntoView would also move the page around the column, because the shell hides
 * its overflow and the browser scrolls hidden boxes too, which pushes the top bar and the rail out of sight. Below the width where the column stops
 * scrolling on its own, the page scrolls and scrollIntoView is the right call.
 */
export function bringIntoView(element: HTMLElement | null): void {
  if (!element) return
  const column = element.closest<HTMLElement>('.main-scroll')
  if (column && getComputedStyle(column).overflowY === 'auto') {
    column.scrollTop += element.getBoundingClientRect().top - column.getBoundingClientRect().top
    return
  }
  element.scrollIntoView?.({ block: 'start' })
}
