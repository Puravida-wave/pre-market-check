import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import { applyTheme, readTheme } from './lib/theme'
import './styles/tokens.css'
import './styles/base.css'
import './styles/components.css'
import './styles/flow.css'
import './styles/shell.css'
import './styles/chapter.css'
import './styles/pipeline.css'
import './styles/visuals.css'
import './styles/panels.css'

// Set the theme before the first paint of the app, so a light choice does not flash dark.
applyTheme(readTheme())

const root = document.getElementById('root')
if (!root) throw new Error('The page has no #root element.')
createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
