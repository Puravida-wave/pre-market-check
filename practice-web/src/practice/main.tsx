import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import { applyTheme, readTheme } from '../shared/lib/theme'
import '../shared/design/tokens.css'
import '../shared/design/base.css'
import '../shared/design/components.css'
import '../shared/design/flow.css'
import '../shared/design/shell.css'
import '../shared/design/chapter.css'
import '../shared/design/pipeline.css'
import '../shared/design/visuals.css'
import '../shared/design/panels.css'

// Set the theme before the first paint of the app, so a light choice does not flash dark.
applyTheme(readTheme())

const root = document.getElementById('root')
if (!root) throw new Error('The page has no #root element.')
createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
