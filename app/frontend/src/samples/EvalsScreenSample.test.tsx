import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { anEvals } from '../features/evals/test/answers'
import { evalsScreen } from '../features/evals/test/evalsScreen'

/**
 * SAMPLE 5 of 6: a screen of the App's page, run by vitest. Copy this file to test what a person sees on a screen.
 *
 * A screen test never reaches into the screen's parts: it opens the whole page at an address over a fake server, waits for what a person
 * would wait for, and says in words what is on the screen. The three steps, each marked below:
 *   1. build the answer the server gives, key for key as it sends it (`anEvals` in features/evals/test/answers.ts; a test says only what it is about
 *      and the builder fills in the rest);
 *   2. open the page at the screen's address over the fake server (`evalsScreen` calls `openApp` in src/test/open.tsx with that answer for the one
 *      read this screen makes: nothing else is answered, so a read the test did not expect fails it);
 *   3. wait for the words with `findBy...` (never a timer), then look with `getBy...` and `queryBy...` by role and name, as a person or a screen reader
 *      would: a test never looks for a class or an id.
 * The same screen's whole test is src/features/evals/EvalsScreen.test.tsx. The rules a test keeps (no skip, no snapshot, no timer) are in
 * src/rules/tests.rules.ts; the page's own rules are held by `npm test` here and by `python3 scripts/check_dashboard.py` at the root.
 *
 * Run only this file, from app/frontend:  NODE_ENV=test npx vitest run src/samples
 */
describe('sample: the Evals screen over a fake server', () => {
  it('is titled Evals and starts with one sentence that says when the day was scored', async () => {
    evalsScreen(anEvals())                                                                          // steps 1 and 2
    expect(await screen.findByRole('heading', { level: 1, name: 'Evals' })).toBeTruthy()           // step 3
    expect((await screen.findByText(/^This day was scored at/)).hasAttribute('data-first-answer')).toBe(true)
  })

  it('says it has not run for a part the server said nothing about, and never shows an empty result as a pass', async () => {
    evalsScreen(anEvals({ path: null, judge: null }))
    expect(await screen.findByText('The path check has not run for this day.')).toBeTruthy()
    expect(screen.getByText('The AI grader has not marked this day.')).toBeTruthy()
    expect(screen.queryByText(/Ran the engine before investigating/)).toBeNull()
  })

  it('asks the server once, for the day the address names', async () => {
    const page = evalsScreen(anEvals(), { search: '?day=best_case' })
    await screen.findByText(/^This day was scored at/)
    expect(page.server.asked().filter((request) => request.includes('/api/evals'))).toEqual(['GET /api/evals?day=best_case'])
  })
})
