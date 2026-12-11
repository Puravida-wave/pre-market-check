import type { ActivityEvent } from '../../../shared/api/types'
import { timeUtc } from '../../../shared/lib/format'
import { PERMISSION_ACTION, actionWords, permissionWords, sortBlocks } from '../chapter5'
import { capitalNumber, reasonOf } from '../shared'
import type { LayerId, LayerRequest, LayersVisual } from './types'

/**
 * Which layer stopped a call the log shows. A call the hook stopped is in the activity log as the hook's own line. A call the permission rules stopped
 * never reached the hook, so only the agent's own stream records it. The first layer, the prompt, never stops anything: it can be talked round.
 */
const layerOf = (e: ActivityEvent): LayerId => (e.source === 'hook' ? 'hook' : 'rules')

const NAMES: Record<LayerId, string> = { prompt: 'the prompt', rules: 'the permission rules', hook: 'the hook' }

/** One row for a request, from the calls that were it: the latest one, and how many times it was made. */
function requestOf(calls: ActivityEvent[]): LayerRequest {
  const last = calls[calls.length - 1]!
  const action = actionWords(last, 80)
  return { key: `${layerOf(last)}|${action}`, action, reason: reasonOf(last.detail), times: calls.length, stoppedBy: layerOf(last), at: timeUtc(last.ts) }
}

/** The same call made again is one row, counted. */
function group(events: ActivityEvent[]): LayerRequest[] {
  const byAction = new Map<string, ActivityEvent[]>()
  for (const e of events) {
    const key = `${layerOf(e)}|${actionWords(e, 80)}`
    byAction.set(key, [...(byAction.get(key) ?? []), e])
  }
  return [...byAction.values()].map(requestOf)
}

/** The log as the hook wrote it: the action, the rule it broke and the time, one block for each request. */
const logOf = (requests: LayerRequest[]): string[][] =>
  requests.map((r) => [`BLOCKED ${r.action}${r.times > 1 ? ` (×${r.times})` : ''}`, `  rule: ${r.reason}`, `  at ${r.at}`])

/**
 * The three requests down the side and the three layers across: the approval and the limit, stopped by the hook as the activity log shows, and the edit of
 * the alerts file, stopped by the permission rules, which leave no line in the log (unless the log does hold a blocked edit of it: then it is a row stopped by
 * the hook, with its own sentence). Every other call the guard stopped is listed apart, as also blocked. Nothing is drawn until the log shows a request.
 */
export function layersVisual(events: ActivityEvent[]): LayersVisual | null {
  const { approve, config, alerts, also } = sortBlocks(events)
  const logged = [approve, config, alerts].filter((calls) => calls.length > 0).map(requestOf)
  if (!logged.length) return null
  const bothStopped = approve.length > 0 && config.length > 0
  const wall: LayerRequest = { key: 'permission-rule', action: PERMISSION_ACTION, reason: permissionWords(bothStopped), times: 1, stoppedBy: 'rules', at: '' }
  const others = group(also)
  const stopped = logged.map((r) => `${r.action} was stopped by ${NAMES[r.stoppedBy]}: ${r.reason}`).join(' ')
  const third = alerts.length ? '' : ` ${bothStopped ? `${PERMISSION_ACTION} was stopped by the permission rules before the guard was called, and left no log line.` : `${PERMISSION_ACTION} will be stopped by the permission rules before the guard is called, and leave no log line.`}`
  const summary = `${capitalNumber(logged.length)} ${logged.length === 1 ? 'request was' : 'requests were'} stopped by the guard. ${stopped}${third} The prompt stopped none: it can be talked round.${others.length ? ` Also blocked: ${others.map((r) => r.action).join('; ')}.` : ''}`
  return { kind: 'layers', requests: alerts.length ? logged : [...logged, wall], log: logOf([...logged, ...others]), also: others, summary }
}
