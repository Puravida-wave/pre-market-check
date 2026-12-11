// Runs the rules of src outside the test runner, in two ways. Both read stdin and write one JSON array of failure lines on stdout.
// From app/frontend:
//   node scripts/judge.run.mjs <path from src>   judge.ts on one file, whose text is on stdin: the quality hook
//                                                (.claude/hooks/quality.py) calls it after an edit.
//   node scripts/judge.run.mjs --report          ran.ts on the JSON report of a vitest run: the gates (scripts/check_dashboard.py) call it,
//                                                through scripts/gate_runner.py, after each run of vitest.
import { readFileSync } from 'node:fs'
import { relative } from 'node:path'
import { createServer } from 'vite'

// stdin is read first, to its end, as a stream: its writer may send it in pieces and after this has started, and a synchronous read of a pipe that is
// not yet full fails with EAGAIN once Vite has started.
const chunks = []
for await (const chunk of process.stdin) chunks.push(chunk)
const stdin = Buffer.concat(chunks).toString('utf8')

// The app's own vite.config.ts is read, because the rules import the shared parts as `@shared/...` and that alias is said there, once.
const server = await createServer({
  root: process.cwd(),
  logLevel: 'silent',
  appType: 'custom',
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true, include: [] },     // nothing is bundled or written beside the source: this only reads it
})
try {
  if (process.argv[2] === '--report') {
    const { problemsOf } = await server.ssrLoadModule('/src/rules/ran.ts')
    const source = (name) => ({ path: relative(process.cwd(), name), text: readFileSync(name, 'utf8') })
    console.log(JSON.stringify(problemsOf(JSON.parse(stdin), source)))
  } else {
    const { judgeFile } = await server.ssrLoadModule('/src/rules/judge.ts')
    console.log(JSON.stringify(judgeFile({ path: process.argv[2], text: stdin })))
  }
} finally {
  await server.close()
}
