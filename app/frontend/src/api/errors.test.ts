import { ApiError, CODE } from '@shared/api/errors'
import { describe, expect, it } from 'vitest'
import { isRefusal, isServerLost, shouldRetry } from './errors'

const refusal = (status: number) => new ApiError(status, 'some_code', 'A plain sentence.')
const lost = new ApiError(0, CODE.network, 'The app could not reach the server.')
const slow = new ApiError(0, CODE.timeout, 'The server took too long to answer.')
const unreadable = new ApiError(200, CODE.badResponse, 'The server sent back something the app did not understand.')

describe('a refusal is the server answering no', () => {
  it.each([400, 403, 404, 409])('is any %i: the server spoke, and said what is wrong', (status) => {
    expect(isRefusal(refusal(status))).toBe(true)
  })

  it.each([200, 500, 503])('is not %i', (status) => {
    expect(isRefusal(refusal(status))).toBe(false)
  })

  it('is not a lost server, and not something that is not an ApiError', () => {
    expect(isRefusal(lost)).toBe(false)
    expect(isRefusal(new Error('boom'))).toBe(false)
  })
})

describe('the server is lost when the page cannot reach it, or the server fails', () => {
  it('is lost on no network, a timeout and a server error', () => {
    expect(isServerLost(lost)).toBe(true)
    expect(isServerLost(slow)).toBe(true)
    expect(isServerLost(refusal(500))).toBe(true)
    expect(isServerLost(refusal(503))).toBe(true)
  })

  it('is not lost when the server answered, whatever it answered: a refusal is the server speaking', () => {
    expect(isServerLost(refusal(404))).toBe(false)
    expect(isServerLost(refusal(409))).toBe(false)
  })

  it('is not lost when the server answered with what the page cannot read, and not lost for a mistake of the page\'s own', () => {
    expect(isServerLost(unreadable)).toBe(false)
    expect(isServerLost(new TypeError('x is undefined'))).toBe(false)
  })
})

describe('a read that failed is tried once more, unless the server said no', () => {
  it('retries a lost server and a server error once', () => {
    expect(shouldRetry(0, lost)).toBe(true)
    expect(shouldRetry(0, refusal(503))).toBe(true)
    expect(shouldRetry(1, lost)).toBe(false)
  })

  it('never retries a refusal: asking again gets the same sentence', () => {
    expect(shouldRetry(0, refusal(409))).toBe(false)
    expect(shouldRetry(0, refusal(404))).toBe(false)
  })

  it('never retries what is the page\'s own mistake', () => {
    expect(shouldRetry(0, new TypeError('x is undefined'))).toBe(false)
  })
})
