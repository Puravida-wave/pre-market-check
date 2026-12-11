import { fireEvent, screen, within } from '@testing-library/react'
import { aPipelineWithNoRun } from '../../../test/answers'
import { openApp } from '../../../test/open'
import { aChecksRun } from './answers'

export const CHECKS = 'Run the checks'
type Answers = NonNullable<Parameters<typeof openApp>[0]>['answers']

/** A day with no run, on Sources, whose card holds the button: the screen of a tool that needs no other part. */
export function open(answers: Answers = {}, search = '') {
  return openApp({
    hash: '/sources',
    search,
    answers: { 'GET /api/pipeline': { json: aPipelineWithNoRun() }, 'POST /api/checks': { json: aChecksRun() }, ...answers },
  })
}
export const openDialog = async () => {
  fireEvent.click(await screen.findByRole('button', { name: CHECKS }))
  return within(await screen.findByRole('dialog', { name: CHECKS }))
}
export const typeName = (dialog: ReturnType<typeof within>, name: string) => fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: name } })
