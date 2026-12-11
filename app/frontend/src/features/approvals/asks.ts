import type { DecisionAsk } from '../../components/DecisionForm'

/** What a rejection asks of the person: the reason, which the server keeps in their words. A reason is required, and rejecting is never blocked. */
export const REJECT_ASK: DecisionAsk = { label: 'Why are you rejecting it?', required: 'Say why you are rejecting it.' }

/** What an approval asks of the person: a note, if they have one. */
export const APPROVE_ASK: DecisionAsk = { label: 'Note (optional)' }
