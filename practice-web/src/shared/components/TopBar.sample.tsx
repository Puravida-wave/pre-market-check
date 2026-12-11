import { TopBar } from './TopBar'

/** Copy this: the bar of an app. The name is not a heading when every screen holds the page's one heading; the right side holds the app's links. */
export function TopBarSample() {
  return (
    <TopBar brand="Pre-market desk" heading={false} subtitle="practice · Wednesday 4 November 2026" pill={{ text: '07:45 UTC', label: 'Markets judged at' }}>
      <a href="#/run">Run</a>
    </TopBar>
  )
}
