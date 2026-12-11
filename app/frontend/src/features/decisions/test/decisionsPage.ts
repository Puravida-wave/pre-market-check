import { aMeta } from '../../../test/meta'
import { openApp } from '../../../test/open'
import type { Answers } from '../../../test/sent'
import type { Feedback } from '../types'
import { aFeedback } from './answers'

/** What a test may hand the page besides the feedback: the address, and the answers of the fake server that are laid over the page's own. */
type Options = Omit<NonNullable<Parameters<typeof openApp>[0]>, 'hash' | 'answers'> & { answers?: Answers }

/** The Record screen over a fake server that answers GET /api/feedback with this day, and the desk, whose roles the rows name. */
export const decisions = (feedback: Feedback = aFeedback(), { answers, ...options }: Options = {}) =>
  openApp({ hash: '/record', answers: { 'GET /api/feedback': { json: feedback }, 'GET /api/meta': { json: aMeta() }, ...answers }, ...options })
