import { screen, waitFor } from '@testing-library/react'
import { expect } from 'vitest'

/**
 * The bar of the page: the one header that is not inside a screen. (A screen's own title is a `header` too, and Testing Library takes every `header`
 * for a banner, so the role alone does not tell them apart.)
 */
export function deskBar(): HTMLElement {
  const bar = document.querySelector<HTMLElement>('header.dx-top')
  if (bar === null) throw new Error('The page has no bar yet.')
  return bar
}

/** Wait until the page has drawn its bar. */
export async function findDeskBar(): Promise<HTMLElement> {
  await waitFor(() => expect(document.querySelector('header.dx-top')).not.toBeNull())
  return deskBar()
}

/** The tabs, as the bar draws them. */
export const tabsOfTheBar = () => screen.getByRole('navigation', { name: 'Screens' })
