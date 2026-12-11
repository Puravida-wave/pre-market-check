import { QueryClientProvider, type QueryClient } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import type { Api } from '../api/api'
import { ApiProvider } from '../api/context'
import { ToolsProvider } from '../features/tools/ToolsProvider'
import { WhoProvider } from '../features/who/WhoProvider'

/**
 * What every part of the page stands on: the page's one query client, its one client of the server, who is at the page, and the tools a person starts.
 * Who and the tools stand above the screens and the days, so that they last from one to the next.
 */
export function AppProviders({ queryClient, api, children }: { queryClient: QueryClient; api: Api; children: ReactNode }) {
  return (
    <QueryClientProvider client={queryClient}>
      <ApiProvider api={api}>
        <WhoProvider>
          <ToolsProvider>{children}</ToolsProvider>
        </WhoProvider>
      </ApiProvider>
    </QueryClientProvider>
  )
}
