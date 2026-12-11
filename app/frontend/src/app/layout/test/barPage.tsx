import { screen, within } from '@testing-library/react'
import { aPipeline } from '../../../test/answers'
import { deskBar, findDeskBar } from '../../../test/bar'
import { openApp } from '../../../test/open'

type Answers = NonNullable<Parameters<typeof openApp>[0]>['answers']

/** The page on a screen that needs no answer of its own, and its bar, drawn. */
export async function openBar(answers: Answers = {}, search = '') {
  const page = openApp({ hash: '/sources', search, answers: { 'GET /api/pipeline': { json: aPipeline() }, ...answers } })
  await findDeskBar()
  return page
}
export const bar = () => within(deskBar())
export const wordsOf = (element: HTMLElement): string => (element.textContent ?? '').replace(/\s+/g, ' ')
export const strip = () => screen.getByRole('group', { name: 'Where the run stands' })
export const tabs = () => within(screen.getByRole('navigation', { name: 'Screens' }))
