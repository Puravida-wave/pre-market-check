// The join, at the client: every answer recorded from the real server is asked for again through the App's own client, the way a screen asks, and the
// client must send what was sent then. Every recorded refusal must reach a screen as the server's own sentence.
// Left out of the old page's test: that the page's readers (normalise) read every answer without refusing it and keep every key the contract names. The App
// has no such readers: its client hands on what the server sent, the server checks every answer it gives against its model, and the page's types are
// generated from that model. A call the server answered must still not come back as a failure.
import { describe, expect, it } from 'vitest'
import { ASK, ask, NEVER_ASKED } from './test/ask'
import { endpointOf, shapeOf } from './test/keys'
import { textsAt } from './test/pick'
import { changesSeen, everyRecorded, refusals, type Recorded } from './test/real'
import { ApiError, plainMessage } from './test/theirs'

const endpoint = (one: Recorded): string => endpointOf(one.method, one.path)
const answered = everyRecorded().filter((one) => one.status < 400)
const askedByThePage = (one: Recorded): boolean => !(endpoint(one) in NEVER_ASKED)

/** The sentence a screen has to show for what the client gave: the refusal's, or the one the client hands on in place of a board. */
function sentenceFor(kept: unknown, refusal: unknown): string {
  return refusal === null ? textsAt(kept, 'message').join(' ') : plainMessage(refusal)
}

describe('the client asks for every answer the real server gave', () => {
  it('has answers to ask for', () => {
    expect(answered.filter(askedByThePage).length).toBeGreaterThan(0)
  })

  it('asks for every endpoint that was recorded, or says why the page never asks for it', () => {
    const neither = [...new Set(answered.map(endpoint))].filter((name) => !(name in ASK) && !(name in NEVER_ASKED))
    expect(neither).toEqual([])
    expect(Object.keys(NEVER_ASKED).filter((name) => name in ASK)).toEqual([])
  })

  it('has a row in the contract table for every endpoint that was recorded', () => {
    for (const name of new Set(everyRecorded().map(endpoint))) expect(() => shapeOf(name), name).not.toThrow()
  })

  for (const one of answered.filter(askedByThePage)) {
    it(`${one.name}: the client asks as it was asked`, async () => {
      const { server, replay, refusal } = await ask(one)
      if (refusal !== null) throw refusal
      expect(replay.unanswered(server.asked())).toEqual([])
      expect(changesSeen(server.seen)).toEqual(one.method === 'GET' ? [] : [{ method: one.method, path: one.path, body: one.sent }])
    })
  }
})

describe("every refusal reaches a screen as the server's own sentence", () => {
  it('has refusals to read', () => {
    expect(refusals().filter(askedByThePage).length).toBeGreaterThan(0)
  })

  for (const one of refusals().filter(askedByThePage)) {
    it(`${one.name}: ${one.status} ${textsAt(one.answer, 'error.code').join()}`, async () => {
      const sentence = textsAt(one.answer, 'error.message')
      expect(sentence).toHaveLength(1)
      const { kept, refusal } = await ask(one)
      expect(sentenceFor(kept, refusal)).toBe(sentence[0])
      if (refusal === null) return
      expect(refusal).toBeInstanceOf(ApiError)
      expect(refusal).toMatchObject({ status: one.status, code: textsAt(one.answer, 'error.code')[0] })
    })
  }
})
