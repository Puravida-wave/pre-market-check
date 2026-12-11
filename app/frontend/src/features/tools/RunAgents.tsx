import { useState } from 'react'
import { AgentsDialogs } from './AgentsDialogs'
import { RunAgentsButton, type AgentsAsk } from './RunAgentsButton'

/**
 * Run the agents, or Stop them while they work, with its dialogs: the button as Run draws it, one way (the Run steps panel has its own button for the
 * lead's step, with the same dialogs). Whether the agents work is the caller's: it reads that from the server.
 */
export function RunAgents({ working }: { working: boolean }) {
  const [asked, setAsked] = useState<AgentsAsk | null>(null)
  return (
    <>
      <RunAgentsButton working={working} onAsk={setAsked} />
      <AgentsDialogs asked={asked} onClose={() => setAsked(null)} />
    </>
  )
}
