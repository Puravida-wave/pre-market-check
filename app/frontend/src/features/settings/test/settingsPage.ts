import { waitFor } from '@testing-library/react'
import { expect } from 'vitest'
import type { Controls } from '../../../api/controls'
import { aControls } from '../../../test/controls'
import { aDeskAnswer } from '../../who/test/answers'
import { openApp } from '../../../test/open'
import { answer } from '../../../test/screen'
import { iAm } from '../../../test/who'

type Options = NonNullable<Parameters<typeof openApp>[0]>

/** What Settings is opened with: the controls of the practice morning with a part changed, and what else the fake server answers. */
interface Opened {
  search?: string
  answers?: Options['answers']
  /** Say who you are first, as this saved person: the name, and what the bar then says. */
  name?: { name: string; bar: string }
}

/** The page on Settings over the controls given, once the screen has read them and said its first sentence. */
export async function openSettings(controls: Partial<Controls> = {}, { search = '', answers = {}, name }: Opened = {}) {
  const page = openApp({
    hash: '/settings',
    search,
    answers: { 'GET /api/controls': { json: aControls(controls) }, 'PUT /api/desk': { json: aDeskAnswer() }, ...answers },
  })
  await waitFor(() => expect(answer()).not.toBe(''))
  if (name !== undefined) await iAm(name.name, name.bar)
  return page
}

/** Said by a person who is saved on the desk and may set a limit. */
export const ANA_SAID = { name: 'Ana Ruiz', bar: 'Ana Ruiz, AOMC analyst. Change who you are' }
