import '@shared/design/tokens.css'
import '../styles/tokens.css'
import '@shared/design/base.css'
import '@shared/design/components.css'
import { startApp } from './start'

// The App is light, whatever the computer's own setting: its page (index.html) says so, and its tokens are the desk's (data-app="desk").

const root = document.getElementById('root')
if (root === null) throw new Error('The page has no #root element.')
startApp(root)
