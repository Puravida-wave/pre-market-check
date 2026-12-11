import { createHttp } from '@shared/api/http'
import type { ReactNode } from 'react'
import { createApi } from '../api/api'
import { AppProviders } from '../app/providers'
import { createQueryClient } from '../app/queryClient'
import { fakeServer } from './fakeServer'

/** What a test of a hook or a part of the page stands on: the page's own providers, over a fake server. */
export function pageOver(answers: Parameters<typeof fakeServer>[0]) {
  const server = fakeServer(answers)
  const client = createQueryClient()
  const api = createApi(createHttp({ fetch: server.fetch, metaToken: () => 'a-token-for-the-tests' }))
  const wrapper = ({ children }: { children: ReactNode }) => <AppProviders queryClient={client} api={api}>{children}</AppProviders>
  return { server, client, api, wrapper }
}
