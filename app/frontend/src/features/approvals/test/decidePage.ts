import { fireEvent, screen, within } from '@testing-library/react'
import { ANA } from '../../../test/meta'
import { openApp } from '../../../test/open'
import { dialogNamed } from '../../../test/parts'
import { iAmThe, SAVES_WHO } from '../../../test/people'
import type { Answers } from '../../../test/sent'

const PLATFORM_SHA = 'a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90'

/** What the page sends when Ana approves the draft to Platform Support on the text she read. */
export const APPROVE_PLATFORM = { day: 'practice', draft: 'Platform Support.md', decision: 'approved', by: 'Ana Ruiz', sha256: PLATFORM_SHA }

/** The address a decision on a draft is sent to, and what the server answers when it takes it. */
export const POST = 'POST /api/drafts/decision'
export const TAKEN = { json: { ok: true, record: { draft: 'Platform Support.md', decision: 'approved' } } }

/** The server's refusal of a person whose role may not decide drafts. */
export const NOT_ALLOWED = { status: 403, json: { error: { code: 'role_not_allowed', message: 'Only the AOMC analyst may approve or reject a draft.' } } }

/** The approvals screen over a server that takes decisions on drafts, with Ana, who may decide them, at the page. */
export async function asAna(answers?: Answers) {
  const page = openApp({ hash: '/to-decide', answers: { ...SAVES_WHO, [POST]: TAKEN, ...answers } })
  await iAmThe(ANA)
  return page
}

/** The card of the draft to Platform Support, once the screen has drawn it. */
export const platformCard = async () => within(await screen.findByRole('article', { name: 'Draft to Platform Support' }))

/** Ana has read the draft to Platform Support, and presses Approve: the second step is open. */
export async function approving(answers?: Answers) {
  const page = await asAna(answers)
  fireEvent.click((await platformCard()).getByRole('button', { name: 'Approve' }))
  return { page, dialog: await dialogNamed('Approve the draft to Platform Support') }
}
