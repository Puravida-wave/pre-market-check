// The words the screens use for the system, held to the files they come from: workflow.json for the steps and states.py for the outcome states.
// A step renamed, added or removed there fails here, and not on the screen of a person in the workshop.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { real } from '../test/real'
import workflowFile from '../../../../workflow.json'
import type { Workflow } from '../../shared/api/types'
import { BUILT_IN } from '../features/pipeline/builds'
import { buildPipeline, SHORT } from '../features/pipeline/model'
import { buildFlowModel } from '../features/run/flow/model'
import { buildTimeline, GROUPS, STEP_TITLE } from '../features/run/timelineModel'
import { workflow as fixture } from '../test/runState'
import { OPEN_STATES, STATE_ORDER, outcomeStates } from '../../shared/lib/states'

const workflow = workflowFile as unknown as Workflow
const steps = workflow.steps
const keys = steps.map((s) => s.key).sort()
const numbers = steps.map((s) => s.n)

/** The steps no chapter builds: the room meets them in the system view, and a person does them on the board and in the files. */
const IN_NO_CHAPTER = ['hold_or_trade', 'remember']

describe('the steps of workflow.json, as the screens name them', () => {
  it('has the sixteen steps, numbered 1 to 16, in three phases that name every step once', () => {
    expect(numbers).toEqual(Array.from({ length: steps.length }, (_, i) => i + 1))
    expect(steps).toHaveLength(16)
    expect(workflow.blocks).toHaveLength(3)
    expect(workflow.blocks.flatMap((b) => b.steps ?? [])).toEqual(numbers)
    expect(steps.every((s) => workflow.blocks.find((b) => b.id === s.block)?.steps?.includes(s.n))).toBe(true)
  })

  it('has a desk title and a short name for the strip, and nothing left over, for every step key', () => {
    expect(Object.keys(STEP_TITLE).sort()).toEqual(keys)
    expect(Object.keys(SHORT).sort()).toEqual(keys)
  })

  it('draws every step in the flow, once, and lists every step once in the timeline', () => {
    const model = buildFlowModel(null, workflow, 22)
    const drawn = [...model.code, ...(model.lead ? [model.lead] : []), ...model.agents, ...model.person].map((n) => n.step)
    expect(drawn.every((n) => n !== null)).toBe(true)
    expect([...new Set([...drawn, ...model.helpers.map((h) => h.step)])].sort((a, b) => a! - b!)).toEqual(numbers)
    expect(drawn).toHaveLength(numbers.length - 1)   // every step but 8, which the four helpers stand for, is one node
    expect(GROUPS.flatMap((g) => g.steps).sort((a, b) => a - b)).toEqual(numbers)
  })

  it('names the three phases as the workflow does, in the fallback the timeline keeps for a workflow that has not loaded', () => {
    expect(GROUPS).toEqual(workflow.blocks.map((b) => ({ id: String(b.id), title: b.name, steps: b.steps })))
  })

  it('puts the steps Code does in phase 1, the agents\' in phase 2 and a person\'s in phase 3, as the workflow says who does each', () => {
    const who = new Map(steps.map((s) => [s.n, s.who]))
    const [find, explain, decide] = GROUPS
    expect(find!.steps.every((n) => who.get(n) === 'code')).toBe(true)
    expect(explain!.steps.every((n) => who.get(n) === 'agent' || who.get(n) === 'code')).toBe(true)
    expect(steps.filter((s) => s.who === 'agent').every((s) => explain!.steps.includes(s.n))).toBe(true)
    expect(decide!.steps.filter((n) => who.get(n) === 'person')).toEqual([13, 14])
    expect(steps.filter((s) => s.who === 'person').every((s) => decide!.steps.includes(s.n))).toBe(true)
  })

  it('builds every row of the timeline and every step of the strip from the real workflow, with the desk words and not the workflow\'s own', () => {
    const rows = buildTimeline(null, workflow).flatMap((g) => g.rows)
    expect(rows.map((r) => r.key)).toEqual(GROUPS.flatMap((g) => g.steps).map((n) => steps.find((s) => s.n === n)!.key))
    expect(rows.every((r) => r.title === STEP_TITLE[r.key])).toBe(true)
    const strip = buildPipeline(1, null, workflow, [], false).groups.flatMap((g) => g.steps)
    expect(strip.map((s) => s.key).sort()).toEqual(keys)
    expect(strip.every((s) => s.name === SHORT[s.key])).toBe(true)
  })

  it('has a chapter for every step the pipeline says a chapter builds, and no step that does not exist', () => {
    const known = new Set([...keys, 'guard', 'scoring'])
    for (const [chapter, built] of Object.entries(BUILT_IN)) expect(built.every((key) => known.has(key)), `chapter ${chapter}`).toBe(true)
    const builtBySome = (key: string) => Object.values(BUILT_IN).some((built) => built.includes(key))
    expect(keys.filter((key) => !builtBySome(key))).toEqual(IN_NO_CHAPTER)
  })

  it('is what the tests\' own fixture says, so the fixture cannot drift from the real file', () => {
    expect(fixture.steps.map((s) => [s.n, s.key, s.who, s.name, s.block])).toEqual(steps.map((s) => [s.n, s.key, s.who, s.name, s.block]))
    expect(fixture.blocks.map((b) => [b.id, b.name, b.steps])).toEqual(workflow.blocks.map((b) => [b.id, b.name, b.steps]))
  })
})

describe('the outcome states, as premarket/core/states.py lists them', () => {
  const source = readFileSync(resolve(process.cwd(), '../premarket/core/states.py'), 'utf8')   // the tests run from the practice-web folder
  const values = Object.fromEntries([...source.matchAll(/^([A-Z_]+) = "([a-z_]+)"$/gm)].map((m) => [m[1]!, m[2]!]))
  const list = (name: string): string[] => {
    const body = new RegExp(`^${name} = [\\[(]([^\\])]*)[\\])]`, 'm').exec(source)![1]!
    return body.split(',').map((n) => n.trim()).filter(Boolean).map((n) => values[n]!)
  }

  it('has the same seven, in the same order, as the app\'s words and colours for them, and as the server sends in GET /api/meta', () => {
    expect(STATE_ORDER).toEqual(list('ALL_STATES'))
    expect(STATE_ORDER).toHaveLength(7)
    expect(real.meta.states).toEqual(STATE_ORDER)
  })

  it('names the states a person is asked to look at: the ones the agent must explain and may never erase, all of them still unresolved', () => {
    expect([...OPEN_STATES].sort()).toEqual(list('MUST_EXPLAIN_STATES').sort())
    expect(OPEN_STATES.every((s) => list('UNRESOLVED_STATES').includes(s))).toBe(true)
  })

  it('takes the server\'s list, and offers nothing when it sends none or names only states this app has no words for', () => {
    expect(outcomeStates(real.meta.states)).toEqual(STATE_ORDER)
    expect(outcomeStates(['discrepancy', 'unknown_to_this_app'])).toEqual(['discrepancy'])
    expect(outcomeStates([])).toEqual([])
    expect(outcomeStates(['nothing', 'known'])).toEqual([])
  })
})
