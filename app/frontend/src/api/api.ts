import type { Http } from '@shared/api/http'
import type { paths } from './schema'

// The typed face of the server: the paths, the queries, the bodies and the answers are the ones of the OpenAPI document the backend generates
// (schema.d.ts), so a path that does not exist, a query the endpoint does not take and an answer read wrongly are errors of the type checker.
// What goes over the wire is the shared client's (token, content type, refusals as ApiError, time limit): this file adds the types and the address.

/** The ways a caller may stop a call, or limit its time. */
interface CallOptions {
  signal?: AbortSignal
  /** The page's time limit for the call; `null` for a call the server ends itself, so the page sets none. */
  timeoutMs?: number | null
}

type Method = 'get' | 'post' | 'put'

/** The paths of a document that have this method. */
type PathsWith<Paths, M extends Method> = { [P in keyof Paths]: Paths[P] extends { [K in M]: object } ? P : never }[keyof Paths]

type Operation<Paths, P extends keyof Paths, M extends Method> = Paths[P] extends { [K in M]: infer Op } ? Op : never

type Parameters_<Op> = Op extends { parameters: infer P } ? P : never

/** The part of an operation's parameters under `kind` (`query`, `path`), without the "may be absent" the generator writes for each. */
type Part<Op, Kind extends 'query' | 'path'> = Parameters_<Op> extends { [K in Kind]?: infer V } ? Exclude<V, undefined> : never

type Needs<Op, Kind extends 'query' | 'path', Key extends string, Required_ extends boolean> = [Part<Op, Kind>] extends [never]
  ? unknown
  : Required_ extends true
    ? { [K in Key]: Part<Op, Kind> }
    : { [K in Key]?: Part<Op, Kind> }

type Body<Op> = Op extends { requestBody: { content: { 'application/json': infer B } } } ? { body: B } : unknown

/** What a call of this operation takes: its path parts, its query, its body (when it has them) and the caller's options. */
type Args<Op> = CallOptions & Needs<Op, 'path', 'params', true> & Needs<Op, 'query', 'query', false> & Body<Op>

/** The answer of an operation: the JSON of its 200. */
export type Answer<Op> = Op extends { responses: { 200: { content: { 'application/json': infer A } } } } ? A : never

/** The arguments of a call as a list: absent when the operation asks for nothing. */
type Rest<Op> = object extends Args<Op> ? [options?: Args<Op>] : [options: Args<Op>]

export interface Api<Paths extends object = paths> {
  get<P extends PathsWith<Paths, 'get'> & keyof Paths>(path: P, ...options: Rest<Operation<Paths, P, 'get'>>): Promise<Answer<Operation<Paths, P, 'get'>>>
  post<P extends PathsWith<Paths, 'post'> & keyof Paths>(path: P, ...options: Rest<Operation<Paths, P, 'post'>>): Promise<Answer<Operation<Paths, P, 'post'>>>
  put<P extends PathsWith<Paths, 'put'> & keyof Paths>(path: P, ...options: Rest<Operation<Paths, P, 'put'>>): Promise<Answer<Operation<Paths, P, 'put'>>>
}

/** What the call carries besides its path: whatever the operation takes, read here by name and never by its type. */
interface Carried extends CallOptions {
  params?: Record<string, string>
  query?: Record<string, string | undefined>
  body?: unknown
}

/** The part of a path that a call must name: a call that does not is a mistake of the page's own, and is said so, never sent with a blank in its place. */
function paramOf(path: string, name: string, params: Carried['params']): string {
  const value = params?.[name]
  if (value === undefined) throw new Error(`The call to ${path} did not name ${name}.`)
  return encodeURIComponent(value)
}

/** The address of a call: the parts of the path in their places and the query after them, each text encoded, a key with no value left out. */
function addressOf(path: string, options: Carried | undefined): string {
  const filled = path.replace(/\{(\w+)\}/g, (_whole, name: string) => paramOf(path, name, options?.params))
  const query = options?.query
  if (query === undefined) return filled
  const pairs = Object.entries(query).flatMap(([key, value]) => (value === undefined ? [] : [`${encodeURIComponent(key)}=${encodeURIComponent(value)}`]))
  return pairs.length === 0 ? filled : `${filled}?${pairs.join('&')}`
}

/** The typed client over the shared one. `Paths` is the generated document's; a test may give another. */
export function createApi<Paths extends object = paths>(http: Http): Api<Paths> {
  const send = <Answered>(method: 'GET' | 'POST' | 'PUT', path: string, options: Carried | undefined): Promise<Answered> => (
    http.request<Answered>(method, addressOf(path, options), { body: options?.body, signal: options?.signal, timeoutMs: options?.timeoutMs })
  )
  return {
    get: (path, ...[options]) => send('GET', String(path), options),
    post: (path, ...[options]) => send('POST', String(path), options),
    put: (path, ...[options]) => send('PUT', String(path), options),
  }
}
