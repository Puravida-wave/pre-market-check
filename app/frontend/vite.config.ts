import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { loadEnv } from 'vite'
import { defineConfig } from 'vitest/config'

// The App's page, built into dist/ for the backend (app/backend) to serve. In development the dev server forwards /api to the backend.
//   DESK_DEV_PORT  the dev server's own port (5180 by default)
//   DESK_API_PORT  the backend's port (8810 by default: never 8800, the current App, or 8765, the Practice app)
// The backend rejects any Origin that is not itself, so the forwarded request drops the Origin header.
const DEV_PORT = '5180'
const API_PORT = '8810'

/**
 * The parts the Practice app and this app both use (the client of the server, the words and the checks of the desk, the design system) are one copy,
 * in practice-web/src/shared. This app imports it as `@shared/...`. That folder imports react, and the Practice app's node_modules hold React 18:
 * `dedupe` makes every import of react and react-dom, from there too, resolve to this app's React 19 (tsconfig.json says the same to the type checker).
 */
const SHARED = fileURLToPath(new URL('../../practice-web/src/shared', import.meta.url))

/**
 * What the server answered when the backend's capture recorded it (`real/*.json`), and the table of keys that the contract names (`keys.json`). The tests of
 * the join (src/contract) read them as `@contract/...`; the page itself never does, so the build leaves them out.
 */
const CONTRACT = fileURLToPath(new URL('../contract', import.meta.url))

/** React is a chunk of its own, apart from the app's code, so that a change to the app does not change what the browser has kept of React. */
const CHUNKS = { groups: [{ name: 'vendor-react', test: /node_modules[\\/](?:react|react-dom|scheduler)[\\/]/ }] }

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', 'DESK_')
  return {
    base: './',
    plugins: [react()],
    resolve: { alias: { '@shared': SHARED, '@contract': CONTRACT }, dedupe: ['react', 'react-dom'] },
    build: {
      outDir: 'dist',
      assetsDir: 'assets',
      emptyOutDir: true,
      sourcemap: false,
      rolldownOptions: { output: { codeSplitting: CHUNKS } },
    },
    server: {
      host: '127.0.0.1',
      port: Number(env.DESK_DEV_PORT ?? DEV_PORT),
      strictPort: true,
      // The page and /api share this one origin, so no other page needs CORS: without `false`, Vite lets any page on another local port
      // (Practice, another dev server) read what /api answers through the proxy, which also drops the Origin the backend would check.
      cors: false,
      // The server may read this app's folder, the shared one and the recorded contract, and nothing else.
      fs: { allow: ['.', SHARED, CONTRACT] },
      proxy: {
        '/api': {
          target: `http://127.0.0.1:${env.DESK_API_PORT ?? API_PORT}`,
          changeOrigin: true,
          configure: (proxy) => {
            proxy.on('proxyReq', (proxyReq) => {
              proxyReq.removeHeader('origin')
            })
          },
        },
      },
    },
    test: {
      environment: 'jsdom',
      include: ['src/**/*.test.{ts,tsx}'],
      setupFiles: ['./src/test/setup.ts'],
      // Stylesheets are not drawn in jsdom, but a test may read one as text (`layout.css?raw`): those, and only those, are let through.
      css: { include: [/\.css\?raw$/] },
      // The production build of React has no act(), and the shell may say production: the tests always run the development build.
      env: { NODE_ENV: 'test' },
    },
  }
})
