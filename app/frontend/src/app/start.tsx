import type { Http } from '@shared/api/http'
import { createHttp } from '@shared/api/http'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router/dom'
import { createApi } from '../api/api'
import { AppProviders } from './providers'
import { createQueryClient } from './queryClient'
import { createAppRouter } from './router'

/** The page, running: `stop` takes it down again. */
export interface Started {
  stop: () => void
}

/**
 * Starts the desk in `root`: one query client, one client of the server (the shared one, with the token of the page's own `<meta name="app-token">`),
 * one router. `http` is given only by a test, which stands in for the server.
 */
export function startApp(root: HTMLElement, http: Http = createHttp()): Started {
  const queryClient = createQueryClient()
  const router = createAppRouter()
  const page = createRoot(root)
  page.render(
    <StrictMode>
      <AppProviders queryClient={queryClient} api={createApi(http)}>
        <RouterProvider router={router} />
      </AppProviders>
    </StrictMode>,
  )
  return {
    stop: () => {
      page.unmount()
      router.dispose()
      queryClient.clear()
    },
  }
}
