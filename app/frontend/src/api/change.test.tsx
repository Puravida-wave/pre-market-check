import { ApiError } from '@shared/api/errors'
import { useQuery } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aPipeline } from '../test/answers'
import { pageOver } from '../test/page'
import { useChange } from './change'
import { isRefusal } from './errors'
import { pipelineQuery } from './pipeline'
import { useApi } from './context'

const CHECKS = { json: { ok: true, run_id: 'run-1', lines: [{ n: 1, key: 'inputs', summary: 'Read 12 inputs.' }] } }

/** What a screen has: a change to send, and a read it shows. */
function useScreen() {
  const api = useApi()
  return {
    pipeline: useQuery(pipelineQuery(api, undefined)),
    checks: useChange((sending, by: string) => sending.post('/api/checks', { body: { by } })),
  }
}

describe('a change the person asks for', () => {
  it('is sent as a POST with the page\'s token, as JSON, and answers what the server answered', async () => {
    const page = pageOver({ 'POST /api/checks': CHECKS })
    const { result } = renderHook(() => useChange((api, by: string) => api.post('/api/checks', { body: { by } })), { wrapper: page.wrapper })
    await act(async () => { await result.current.mutateAsync('Dana') })
    const [sent] = page.server.seen
    expect(sent?.method).toBe('POST')
    expect(sent?.headers.get('X-App-Token')).toBe('a-token-for-the-tests')
    expect(sent?.headers.get('Content-Type')).toContain('application/json')
    expect(sent?.body).toEqual({ by: 'Dana' })
    await waitFor(() => expect(result.current.data?.run_id).toBe('run-1'))
  })

  it('makes every read of the screens out of date when it worked, so that they show what it changed', async () => {
    const page = pageOver({ 'GET /api/pipeline': { json: aPipeline() }, 'POST /api/checks': CHECKS })
    const { result } = renderHook(useScreen, { wrapper: page.wrapper })
    await waitFor(() => expect(result.current.pipeline.data).toBeDefined())
    await act(async () => { await result.current.checks.mutateAsync('Dana') })
    await waitFor(() => expect(page.server.asked().filter((asked) => asked === 'GET /api/pipeline')).toHaveLength(2))
  })

  it('is refused in the server\'s own sentence, as an error that says it is a refusal, and leaves the reads as they are', async () => {
    const page = pageOver({
      'GET /api/pipeline': { json: aPipeline() },
      'POST /api/checks': { status: 403, json: { error: { code: 'person_not_saved', message: 'Dana is not a saved person.' } } },
    })
    const { result } = renderHook(useScreen, { wrapper: page.wrapper })
    await waitFor(() => expect(result.current.pipeline.data).toBeDefined())
    await act(async () => { await result.current.checks.mutateAsync('Dana').catch(() => undefined) })
    await waitFor(() => expect(result.current.checks.error).toBeInstanceOf(ApiError))
    const error = result.current.checks.error
    expect(error?.message).toBe('Dana is not a saved person.')
    expect(error !== null && isRefusal(error)).toBe(true)
    expect(page.server.asked().filter((asked) => asked === 'GET /api/pipeline')).toHaveLength(1)
  })

  it('is never sent twice by the page itself, even when the server failed: a person decides to try again', async () => {
    const page = pageOver({ 'POST /api/checks': { status: 500, json: { error: { code: 'server_error', message: 'It broke.' } } } })
    const { result } = renderHook(() => useChange((api, by: string) => api.post('/api/checks', { body: { by } })), { wrapper: page.wrapper })
    await act(async () => { await result.current.mutateAsync('Dana').catch(() => undefined) })
    expect(page.server.asked()).toEqual(['POST /api/checks'])
  })
})
