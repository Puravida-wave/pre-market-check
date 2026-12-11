import type { openApp } from './open'

/** What a test hands the fake server besides the page's own reads: the answers it gives, by `METHOD /address`. */
export type Answers = NonNullable<NonNullable<Parameters<typeof openApp>[0]>['answers']>

/** The changes the page sent (every POST), as the fake server saw them. */
export const posted = (page: Pick<ReturnType<typeof openApp>, 'server'>) => page.server.seen.filter((one) => one.method === 'POST')
