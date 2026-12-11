import { ApiError, CODE } from '@shared/api/errors'

// What the page does with a failed call depends on who failed: the server saying no, or the server not there. The error itself is the shared client's
// ApiError: the server's refusal {"error": {"code", "message"}} with its status, or a code the client raised (`network`, `timeout`, `bad_response`).

/** The server answered and said no: a request it did not accept, a thing it will not do, a clash with what is on record. Its message is shown word for word. */
export function isRefusal(error: unknown): error is ApiError {
  return error instanceof ApiError && error.status >= 400 && error.status < 500
}

/**
 * The page cannot reach the server: no network, a timeout, or a server that fails (5xx). An answer the page cannot read (`bad_response`) is the server
 * speaking, and so is every refusal. A mistake of the page's own is not a lost server: it is a fault to see, not to hide behind "lost".
 */
export function isServerLost(error: unknown): boolean {
  if (!(error instanceof ApiError)) return false
  return error.code === CODE.network || error.code === CODE.timeout || (error.status >= 500 && error.code !== CODE.badResponse)
}

/**
 * Whether a read that failed is asked again: once, when the server may only have stumbled. Never after a refusal (the same question gets the same
 * sentence) and never after a fault of the page's own.
 */
export function shouldRetry(failures: number, error: unknown): boolean {
  return failures < 1 && error instanceof ApiError && !isRefusal(error)
}
