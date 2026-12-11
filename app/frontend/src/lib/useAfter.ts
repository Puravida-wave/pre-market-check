import { useEffect, useState } from 'react'

/**
 * Whether `on` has lasted `ms` without a break. A state that is over before that is never told: it begins to count again the next time it is on.
 * For words that would otherwise come and go each time the page reads again.
 */
export function useAfter(on: boolean, ms: number): boolean {
  const [lasted, setLasted] = useState(false)
  useEffect(() => {
    if (!on) return undefined
    const timer = setTimeout(() => setLasted(true), ms)
    return () => {
      clearTimeout(timer)
      setLasted(false)
    }
  }, [on, ms])
  return on && lasted
}
