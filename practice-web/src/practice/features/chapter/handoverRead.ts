import { createHttp } from '../../../shared/api/http'
import type { HandoverResult } from '../../../shared/api/types'

const http = createHttp()

/**
 * The handover note as it is on disk, read with `GET /api/handover`: the note a person's button wrote, or one Claude wrote with `premarket handover`.
 * Reading writes nothing. Null while no note is written.
 */
export async function readHandoverNote(): Promise<HandoverResult | null> {
  const answer = await http.request<{ written?: unknown; text?: unknown; path?: unknown }>('GET', '/api/handover')
  if (answer.written !== true || typeof answer.text !== 'string') return null
  return { ok: true, text: answer.text, path: typeof answer.path === 'string' && answer.path ? answer.path : 'runs/handover.md' }
}
