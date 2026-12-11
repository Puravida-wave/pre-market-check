import { createHttp } from '@shared/api/http'
import { useQueryClient } from '@tanstack/react-query'
import { renderHook, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { createApi } from '../api/api'
import { useApi } from '../api/context'
import { aControls } from '../test/controls'
import { fakeServer } from '../test/fakeServer'
import { aMeta } from '../test/meta'
import { aMorning } from '../test/morning'
import { aScheduler } from '../test/scheduler'
import { AppProviders } from './providers'
import { createQueryClient } from './queryClient'
import { startApp, type Started } from './start'

describe('the providers of the page', () => {
  const api = createApi(createHttp({ fetch: fakeServer({}).fetch, metaToken: () => 't' }))

  it('hand every part of the page the one query client and the one client of the server they were given', () => {
    const queryClient = createQueryClient()
    const seen = renderHook(() => ({ queries: useQueryClient(), api: useApi() }), {
      wrapper: ({ children }) => <AppProviders queryClient={queryClient} api={api}>{children}</AppProviders>,
    })
    expect(seen.result.current.queries).toBe(queryClient)
    expect(seen.result.current.api).toBe(api)
  })

  it('are needed: a hook that asks for the client of the server outside them says what is missing', () => {
    expect(() => renderHook(() => useApi())).toThrow(/outside an ApiProvider/)
  })
})

describe('starting the page', () => {
  let running: { started: Started; root: HTMLElement } | undefined

  afterEach(() => {
    running?.started.stop()
    running?.root.remove()
    running = undefined
  })

  it('draws the desk into the root of the page, on the screen the address names, and asks each read of the bar, and the version, once', async () => {
    const server = fakeServer({
      'GET /api/version': { json: { version: 'v1' } },
      'GET /api/meta': { json: aMeta() },
      'GET /api/morning': { json: aMorning() },
      'GET /api/scheduler': { json: aScheduler() },
      'GET /api/controls': { json: aControls() },
    })
    const root = document.body.appendChild(document.createElement('div'))
    // A screen that reads nothing but what the bar reads: the Board reads more, and its code is a long first fetch.
    window.location.hash = '#/settings'
    running = { root, started: startApp(root, createHttp({ fetch: server.fetch, metaToken: () => 'a-token-for-the-tests' })) }
    expect(await screen.findByRole('navigation', { name: 'Screens' })).toBeTruthy()
    // StrictMode mounts, unmounts and mounts again in development, which drops the first question; the one that stands is the page's own.
    await screen.findByText('Run practice-20261201T213652Z')
    const standing = server.seen.filter((one) => one.signal?.aborted !== true).map((one) => `${one.method} ${one.url}`)
    for (const read of ['GET /api/version', 'GET /api/meta', 'GET /api/morning', 'GET /api/scheduler', 'GET /api/controls']) {
      expect(standing.filter((asked) => asked === read)).toEqual([read])
    }
  })
})
