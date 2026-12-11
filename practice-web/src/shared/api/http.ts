import { ApiError, CODE, messageForStatus } from './errors'
import type { ApiErrorBody } from './types'

type Method = 'GET' | 'POST' | 'PUT' | 'DELETE'

interface RequestOptions {
  body?: unknown
  /** How long the page waits for the answer, 20 seconds when left out; `null` for a call the server ends itself (it has its own limit), so the page sets none. */
  timeoutMs?: number | null
  signal?: AbortSignal
}

export interface Http {
  request<T>(method: Method, path: string, options?: RequestOptions): Promise<T>
  token(): Promise<string>
}

interface HttpDeps {
  fetch?: typeof fetch
  /** Reads <meta name="app-token">. Empty when the server did not fill it in (development). */
  metaToken?: () => string
}

export function readMetaToken(doc: Document = document): string {
  const el = doc.querySelector('meta[name="app-token"]')
  return (el?.getAttribute('content') ?? '').trim()
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  if (typeof value !== 'object' || value === null || !('error' in value)) return false
  const err = (value as { error: unknown }).error
  return typeof err === 'object' && err !== null && typeof (err as { message?: unknown }).message === 'string'
}

export function createHttp(deps: HttpDeps = {}): Http {
  const doFetch: typeof fetch = deps.fetch ?? ((...args) => fetch(...args))
  const metaToken = deps.metaToken ?? readMetaToken
  let cached = ''

  async function send(method: Method, path: string, options: RequestOptions, token: string | null): Promise<Response> {
    const controller = new AbortController()
    const timer = options.timeoutMs === null ? undefined : setTimeout(() => controller.abort(), options.timeoutMs ?? 20000)
    const onAbort = () => controller.abort()
    options.signal?.addEventListener('abort', onAbort, { once: true })
    const headers: Record<string, string> = { Accept: 'application/json' }
    let body: string | undefined
    if (method !== 'GET') {
      headers['Content-Type'] = 'application/json'
      if (token) headers['X-App-Token'] = token
      if (method !== 'DELETE') body = JSON.stringify(options.body ?? {})
    }
    try {
      return await doFetch(path, { method, headers, body, signal: controller.signal, cache: 'no-store' })
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === 'AbortError') {
        throw new ApiError(0, CODE.timeout, 'The server took too long to answer. Try again.')
      }
      throw new ApiError(0, CODE.network, 'The app could not reach the server. Check that it is still running.')
    } finally {
      clearTimeout(timer)
      options.signal?.removeEventListener('abort', onAbort)
    }
  }

  async function parse<T>(res: Response): Promise<T> {
    const text = await res.text()
    let json: unknown = null
    if (text) {
      try {
        json = JSON.parse(text)
      } catch {
        json = null
      }
    }
    if (!res.ok) {
      if (isErrorBody(json)) {
        throw new ApiError(res.status, String(json.error.code || 'error'), json.error.message)
      }
      throw new ApiError(res.status, 'http_' + res.status, messageForStatus(res.status))
    }
    if (json === null) {
      if (res.status === 204 || text === '') return {} as T
      throw new ApiError(res.status, CODE.badResponse, 'The server sent back something the app did not understand.')
    }
    return json as T
  }

  async function token(refresh = false): Promise<string> {
    if (!refresh) {
      if (cached) return cached
      const fromMeta = metaToken()
      if (fromMeta) {
        cached = fromMeta
        return cached
      }
    }
    const res = await send('GET', '/api/session', {}, null)
    const body = await parse<{ token?: string }>(res)
    if (!body.token) throw new ApiError(res.status, CODE.noToken, 'The server did not give this page a session.')
    cached = body.token
    return cached
  }

  async function request<T>(method: Method, path: string, options: RequestOptions = {}): Promise<T> {
    if (method === 'GET') return parse<T>(await send('GET', path, options, null))
    const used = await token()
    let res = await send(method, path, options, used)
    if (res.status === 403) {
      // The server may have been started again with a new token. Ask once and try once more.
      const fresh = await token(true).catch(() => used)
      if (fresh !== used) res = await send(method, path, options, fresh)
    }
    return parse<T>(res)
  }

  return { request, token: () => token() }
}
