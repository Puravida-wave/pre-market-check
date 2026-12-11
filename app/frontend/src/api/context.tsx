import { createContext, useContext, type ReactNode } from 'react'
import type { Api } from './api'

const ApiContext = createContext<Api | null>(null)

/** Hands the page's one client of the server to every hook under it. A test hands in a client over a fake server. */
export function ApiProvider({ api, children }: { api: Api; children: ReactNode }) {
  return <ApiContext value={api}>{children}</ApiContext>
}

/** The client of the server, as the page's provider holds it. */
export function useApi(): Api {
  const api = useContext(ApiContext)
  if (api === null) throw new Error('useApi was called outside an ApiProvider: the page hands its client down from AppProviders.')
  return api
}
