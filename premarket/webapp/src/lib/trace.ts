import type { ItemRule } from '../api/types'
import type { Entry } from './glossary'

const words = (name: string): string => name.replace(/_/g, ' ')

const valueOf = (value: unknown): string => (typeof value === 'object' && value !== null ? JSON.stringify(value) : String(value))

/** The rule that gave an item its state, as a term with a meaning: shown on hover and on focus beside the state, with what the rule was given. */
export function ruleEntry(rule: ItemRule): Entry {
  const inputs = Object.entries(rule.inputs ?? {}).map(([key, value]) => `${words(key)} ${valueOf(value)}`)
  return {
    id: `rule-${rule.name}`,
    term: 'Rule that fired',
    forms: '',
    meaning: `${words(rule.name)}.${inputs.length ? ` It was given: ${inputs.join(', ')}.` : ''} The first rule that matches decides the state.`,
  }
}
