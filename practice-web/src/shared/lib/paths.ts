// The app never shows an absolute path of this computer. A path the server sends is cut down to
// the part inside the repo folder. Anything else is cut to its last two parts.

const REPO_DIRS = new Set([
  'runs', 'inputs', 'docs', 'config', 'evals', 'premarket', 'scripts', 'tests', 'app', 'context',
  '.claude', 'drafts', 'agent.json', 'workflow.json', 'CLAUDE.md', 'README.md',
])

// A drive letter stands alone and has one slash after its colon, so the "s://" of a web address is not one.
const ABSOLUTE =
  /(?:\/(?:Users|home|private|var|tmp|opt|mnt|Volumes|root|usr|srv|etc)\/|(?<![A-Za-z0-9])[A-Za-z]:[\\/](?!\/))[^\s"'`<>)\],;]*/g

export function relativizePath(path: string): string {
  const parts = path.split(/[\\/]+/).filter(Boolean)
  // The first part that names a folder of the repo is where the repo path starts.
  const start = parts.findIndex((part, i) => i > 0 && REPO_DIRS.has(part))
  if (start > 0) return parts.slice(start).join('/')
  return parts.slice(-2).join('/')
}

export function scrubPaths(text: string): string {
  return text.replace(ABSOLUTE, (match) => relativizePath(match))
}

function looksAbsolute(path: string): boolean {
  return /^(?:\/|[A-Za-z]:[\\/])/.test(path)
}

/** For a path that is shown as a label: repo-relative, never absolute. */
export function displayPath(path: string): string {
  return looksAbsolute(path) ? relativizePath(path) : path
}
