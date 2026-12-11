import { useState } from 'react'
import { api } from '../../../../shared/api'
import type { AnswerKey, StateId } from '../../../../shared/api/types'
import { ANSWER_LINES, type AnswerLine } from '../../../chapters/content'
import { Button } from '../../../../shared/ui/ui'
import { capital } from '../../../../shared/lib/format'
import { STATE_LABEL, isStateId, outcomeStates } from '../../../../shared/lib/states'
import { validateApprover } from '../../../../shared/lib/validation'
import { useName } from '../../../state/name'
import { Field, FormNote, NameField } from '../../../../shared/components/FormParts'
import { useSubmit } from './useSubmit'

interface Answer {
  state: StateId | ''
  owner: string
}

type Answers = Record<string, Answer>

/** What a person wrote before: each saved line, found by its name. */
const answersOf = (key: AnswerKey | null): Answers =>
  Object.fromEntries(ANSWER_LINES.map((line) => {
    const saved = key?.expected_findings.find((f) => f.name === line.label)
    return [line.id, { state: saved && isStateId(saved.state) ? saved.state : '', owner: saved?.owner_contains ?? '' }]
  }))

/** The key the server saves: one expected finding for each line, with the outcome and the owner a person chose. */
export function keyOf(answers: Answers): Pick<AnswerKey, 'expected_findings' | 'expected_reviews'> {
  return {
    expected_findings: ANSWER_LINES.map((line: AnswerLine) => ({ name: line.label, item_ids_any: line.itemIds, state: answers[line.id]!.state as StateId, owner_contains: answers[line.id]!.owner })),
    expected_reviews: [],
  }
}

const complete = (answers: Answers): boolean => ANSWER_LINES.every((l) => answers[l.id]!.state !== '' && answers[l.id]!.owner !== '')

/** The owners to choose from: the routing table's own, in its order, as the server lists them; a name saved before that is not in it stays chosen. */
const choicesOf = (owners: string[], saved: string): string[] => (saved && !owners.includes(saved) ? [...owners, saved] : owners)

interface Props {
  day: string
  answerKey: AnswerKey | null
  /** The owners of the routing table, from the server. */
  owners: string[]
  /** The outcome states, from the server. */
  states: string[]
  onSaved: () => void
}

/** The five lines of the answer key: for each, the outcome and the owner a correct run must give. The agents are blocked from reading them. */
export function AnswersForm({ day, answerKey, owners, states, onSaved }: Props) {
  const [answers, setAnswers] = useState<Answers>(() => answersOf(answerKey))
  const [by, setBy] = useName()
  const [tried, setTried] = useState(false)
  const { busy, error, saved, submit } = useSubmit()
  const change = (id: string, patch: Partial<Answer>) => setAnswers((a) => ({ ...a, [id]: { ...a[id]!, ...patch } }))
  const save = () => {
    setTried(true)
    if (!complete(answers) || validateApprover(by)) return
    void submit(async () => {
      await api.putAnswerKey(day, keyOf(answers), by.trim())
      onSaved()
      return 'Saved. The agents are blocked from reading your answers.'
    })
  }
  return (
    <form className="task-form" onSubmit={(e) => { e.preventDefault(); save() }}>
      {ANSWER_LINES.map((line) => (
        <div key={line.id} className="answer-line" role="group" aria-labelledby={`answer-${line.id}`}>
          <p id={`answer-${line.id}`} className="answer-name">{line.label}</p>
          <div className="answer-fields">
            <Field label="Outcome">
              {(id) => (
                <select id={id} className="select" value={answers[line.id]!.state} aria-label={`${line.label}: outcome`} onChange={(e) => change(line.id, { state: e.target.value as StateId | '' })}>
                  <option value="">Choose</option>
                  {outcomeStates(states).map((s) => <option key={s} value={s}>{capital(STATE_LABEL[s])}</option>)}
                </select>
              )}
            </Field>
            <Field label="Owner">
              {(id) => (
                <select id={id} className="select" value={answers[line.id]!.owner} aria-label={`${line.label}: owner`} onChange={(e) => change(line.id, { owner: e.target.value })}>
                  <option value="">Choose</option>
                  {choicesOf(owners, answers[line.id]!.owner).map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              )}
            </Field>
          </div>
        </div>
      ))}
      <NameField value={by} onChange={setBy} invalid={tried && validateApprover(by) !== null} />
      {tried && !complete(answers) && <p className="error-text" role="alert">Choose an outcome and an owner for every line.</p>}
      {tried && complete(answers) && validateApprover(by) && <p className="error-text" role="alert">{validateApprover(by)}</p>}
      <div><Button variant="primary" busy={busy} onClick={save}>Save my answers</Button></div>
      <FormNote saved={saved} error={error} />
    </form>
  )
}
