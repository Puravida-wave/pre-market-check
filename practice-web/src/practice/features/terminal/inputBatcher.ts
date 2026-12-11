/** Keystrokes are collected for a few milliseconds and sent as one request, always in the order they were typed. */
export const BATCH_MS = 15

/** One call may carry 64 KB. A character takes at most 4 bytes in UTF-8, so this many always fit. */
const MAX_CHARS = 16_000

/** Cut a text into pieces of at most MAX_CHARS, never between the two halves of one character. */
export function chunksOf(text: string): string[] {
  const out: string[] = []
  for (let from = 0; from < text.length; ) {
    let to = Math.min(from + MAX_CHARS, text.length)
    const last = text.charCodeAt(to - 1)
    if (to < text.length && last >= 0xd800 && last <= 0xdbff) to -= 1
    out.push(text.slice(from, to))
    from = to
  }
  return out
}

interface InputBatcher {
  push(data: string): void
  /** Send what is waiting now, without waiting for the timer. */
  flush(): void
}

export function createInputBatcher(send: (data: string) => Promise<unknown>, delayMs = BATCH_MS): InputBatcher {
  let waiting = ''
  let timer: ReturnType<typeof setTimeout> | null = null
  // Each request starts after the one before it has answered, so a fast typist is never reordered.
  let sent: Promise<unknown> = Promise.resolve()

  const flush = () => {
    if (timer) clearTimeout(timer)
    timer = null
    for (const piece of chunksOf(waiting)) sent = sent.then(() => send(piece)).catch(() => undefined)
    waiting = ''
  }

  return {
    push(data) {
      waiting += data
      timer ??= setTimeout(flush, delayMs)
    },
    flush,
  }
}
