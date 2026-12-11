import { useState } from 'react'
import { plainMessage } from '../../../../shared/api/errors'

/** The state of a form that saves: busy while it does, the plain sentence when it fails, and a note when it worked. */
export function useSubmit() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState<string | null>(null)
  const submit = async (save: () => Promise<string>) => {
    setBusy(true)
    setError(null)
    setSaved(null)
    try {
      setSaved(await save())
    } catch (e) {
      setError(plainMessage(e))
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, saved, submit }
}
