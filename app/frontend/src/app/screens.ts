import type { ComponentType } from 'react'

/** What a screen's code gives the router when it is fetched: the component that draws it. */
export interface ScreenModule {
  Component: ComponentType
}

/**
 * The two rows of tabs the bar has: the desk, for the people who trade (what to trade, what waits for them, what was decided), and the Engine room, for
 * the people who build and run the system. One row is on the bar at a time, and a plain button switches it.
 */
export type Room = 'desk' | 'engine'

/** One screen of the desk, and one tab of the bar. */
export interface Screen {
  /** The first part of the address: `to-decide` is `#/to-decide`. */
  id: string
  /** The words of the tab in the bar, and the name of the screen. */
  label: string
  /** The row of tabs the screen's tab is in: the bar shows the row of the screen on view. */
  room: Room
  /** Fetches the screen's code. Every screen is a chunk of its own, fetched when it is first opened or when its tab gets the pointer or the keyboard. */
  load: () => Promise<ScreenModule>
  /**
   * Fetches what the screen has docked at the right edge of the window, beside the page and not in it, when it has one: Today's Logs sidebar. A
   * chunk of its own, fetched when the screen is open.
   */
  dock?: () => Promise<ScreenModule>
}

/** The screens, in the order of the tabs: the desk's three, then the Engine room's five. The bar and the router are both built from this one list. */
export const SCREENS: readonly Screen[] = [
  {
    id: 'today',
    label: 'Today',
    room: 'desk',
    load: () => import('../features/board/TodayScreen').then(({ TodayScreen: Component }) => ({ Component })),
    dock: () => import('../features/logs/dock/LogsDock').then(({ LogsDock: Component }) => ({ Component })),
  },
  {
    id: 'to-decide',
    label: 'To decide',
    room: 'desk',
    load: () => import('../features/approvals/ApprovalsScreen').then(({ ApprovalsScreen: Component }) => ({ Component })),
  },
  {
    id: 'record',
    label: 'Record',
    room: 'desk',
    load: () => import('../features/decisions/DecisionsScreen').then(({ DecisionsScreen: Component }) => ({ Component })),
  },
  {
    id: 'run',
    label: 'Run',
    room: 'engine',
    load: () => import('../features/run/RunScreen').then(({ RunScreen: Component }) => ({ Component })),
  },
  {
    id: 'logs',
    label: 'Logs',
    room: 'engine',
    load: () => import('../features/logs/LogsScreen').then(({ LogsScreen: Component }) => ({ Component })),
  },
  {
    id: 'sources',
    label: 'Sources',
    room: 'engine',
    load: () => import('../features/sources/SourcesScreen').then(({ SourcesScreen: Component }) => ({ Component })),
  },
  {
    id: 'evals',
    label: 'Evals',
    room: 'engine',
    load: () => import('../features/evals/EvalsScreen').then(({ EvalsScreen: Component }) => ({ Component })),
  },
  {
    id: 'settings',
    label: 'Settings',
    room: 'engine',
    load: () => import('../features/settings/SettingsScreen').then(({ SettingsScreen: Component }) => ({ Component })),
  },
]
