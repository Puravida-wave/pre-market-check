import { useControls } from '../../api/controls'
import { QueryScreen } from '../../components/QueryScreen'
import { SettingsBody } from './SettingsBody'
import { settingsSentence } from './settingsSentence'
import './settings.css'

/** How the desk controls the system, part by part. The first sentence says when a wall of the harness is down. */
export function SettingsScreen() {
  const controls = useControls()
  return (
    <QueryScreen query={controls} what="The settings" title="Settings" answer={settingsSentence}>
      {(data) => <SettingsBody controls={data} />}
    </QueryScreen>
  )
}
