/**
 * The keys of what the page keeps of the server. Everything the screens read hangs under `desk`: when the server says its version moved, one call
 * marks it all out of date. The version itself is the one read that is not under it, or the watch would mark itself.
 */
export const keys = {
  desk: ['desk'] as const,
  version: (day: string | undefined) => ['version', day ?? null] as const,
}

/** The key of a read the screens make: `deskKey('pipeline', day)`. It hangs under `desk`, so that the page's watch of the server marks it out of date. */
export const deskKey = (...parts: readonly unknown[]) => [...keys.desk, ...parts] as const
