import { createStore, useStore } from './store'

const desk = createStore({ market: 'London', opens: '08:00' })

/** Copy this: a store made once, and a component that reads one slice of it. It is drawn again only when that slice changes. */
export function UseStoreSample() {
  const market = useStore(desk, (state) => state.market)
  return <p>Market: {market} <button type="button" onClick={() => desk.patch({ market: market === 'London' ? 'Tokyo' : 'London' })}>Other market</button></p>
}
