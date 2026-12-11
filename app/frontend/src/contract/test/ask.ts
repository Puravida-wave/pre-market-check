// Asks the App's own client what was asked of the server when an answer was recorded: the call a screen makes for that endpoint, with the recorded day,
// file or body.
import { CHANGES } from './askChanges'
import { READS } from './askReads'
import { endpointOf } from './keys'
import type { Recorded } from './recorded'
import type { Ask } from './request'
import { replayOf } from './replay'
import { pageOver } from './theirs'

/** For each endpoint of the contract, the call the page makes for it. An endpoint the page never asks for has none. */
export const ASK: Readonly<Record<string, Ask>> = { ...READS, ...CHANGES }

/** The endpoints the page never asks its client for, each with the reason. */
export const NEVER_ASKED: Readonly<Record<string, string>> = {
  'GET /api/start': 'the App shows no start page: it opens on Today, and Practice keeps its own start',
  'GET /api/desk': 'the page reads the people and the roles from GET /meta, and PUT /desk answers the same shape',
  'GET /api/session': 'only a development server is asked for the token: the built page has it in its meta tag',
  'GET /api/logs/export': 'the page links to it as a download: the browser fetches the file, and the page reads none of it',
  'GET /api/feedback/file': 'the page opens no file of the feedback folder: Decisions shows its records and the viewer opens the files of a day',
}

/**
 * Ask the App's client what was asked when `one` was recorded, over a fake server that answers with what the real one did. Gives what the client handed
 * back, or what it refused with.
 */
export async function ask(one: Recorded) {
  const endpoint = endpointOf(one.method, one.path)
  const call = ASK[endpoint]
  if (call === undefined) throw new Error(`ask.ts names no call of the client for ${endpoint}. Add it there, or say in NEVER_ASKED why the page never asks.`)
  const replay = replayOf(one.moment, one.method === 'GET' ? [] : [one.name])
  const { api, server } = pageOver(replay.answers)
  const outcome = await call(api, one).then((kept) => ({ kept, refusal: null }), (refusal: unknown) => ({ kept: null, refusal }))
  return { server, replay, ...outcome }
}
