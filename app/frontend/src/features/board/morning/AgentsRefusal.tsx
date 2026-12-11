import { useTools } from '../../tools/useTools'

/** What the server refused when a person asked to run the agents or to stop them, in its own sentence, beside the button that asked. */
export function AgentsRefusal() {
  const { result } = useTools()
  const refused = result !== null && result.tone === 'error' && (result.tool === 'agents' || result.tool === 'stop')
  return refused ? <p role="alert" className="dx-step-refusal">{result.text}</p> : null
}
