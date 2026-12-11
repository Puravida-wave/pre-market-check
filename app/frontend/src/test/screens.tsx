import { SCREENS, type Screen } from '../app/screens'

/**
 * The screens of the desk, each drawn as its title and nothing else. A test of the bar, the layout or the router asks nothing of what a screen reads,
 * so it gets screens that read nothing: a real screen needs the answers of its own, and its code is fetched the first time it is opened.
 */
export const STUB_SCREENS: readonly Screen[] = SCREENS.map((one) => ({ ...one, load: () => Promise.resolve({ Component: () => <h1>{one.label}</h1> }) }))
