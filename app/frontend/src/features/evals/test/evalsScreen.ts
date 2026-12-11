import { openApp } from '../../../test/open'
import type { Evals } from '../queries'

type Options = NonNullable<Parameters<typeof openApp>[0]>

/** What the server answers when it refuses the read: the same question gets the same sentence, so the page does not ask twice. */
export const REFUSED_EVALS = { status: 403, json: { error: { code: 'person_not_saved', message: 'The evals could not be read.' } } }

/** The Evals screen over a fake server that answers GET /api/evals with this answer, and whatever else the test says. */
export const evalsScreen = (answer: Evals, { answers, ...options }: Options = {}) =>
  openApp({ hash: '/evals', answers: { 'GET /api/evals': { json: answer }, ...answers }, ...options })
