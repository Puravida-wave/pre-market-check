import { screen, within } from '@testing-library/react'
import { openApp } from '../../../test/open'
import { SAVES_WHO } from '../../../test/people'
import type { Answers } from '../../../test/sent'

/** The sentence the server gives for the practice morning: two drafts and an explanation wait. */
export const SAID = 'Waiting for you: 2 drafts to decide, 1 explanation to confirm.'

/** The To decide screen over a fake server that saves who a person says they are, with these answers laid over the page's own. */
export const approvals = (answers?: Answers) => openApp({ hash: '/to-decide', answers: { ...SAVES_WHO, ...answers } })

/** The card of the draft to this owner, once the screen has drawn it. */
export const draftCard = async (owner: string) => within(await screen.findByRole('article', { name: `Draft to ${owner}` }))

/** The card of the explanation of this item, once the screen has drawn it. */
export const explanationCard = async (itemId: string) => within(await screen.findByRole('article', { name: `Explanation for ${itemId}` }))
