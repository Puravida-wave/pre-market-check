import { createContext } from 'react'

/** Whether the Claude Code panel is showing, and a way to show it: a prompt that is sent or copied goes there. */
export const PanelContext = createContext<{ open: boolean; show: () => void }>({ open: true, show: () => undefined })
