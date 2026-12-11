import { useEffect } from 'react'

/**
 * The title of the tab names the screen and the product. Once the desk has said its mode and the day, it begins with the mode, so that a sandbox tab can
 * never be taken for the real one, and ends with the day.
 */
export function useDocumentTitle(screen: string, mode: string | undefined, day: string | undefined): void {
  useEffect(() => {
    const product = `${screen} - Pre-market checks`
    document.title = mode === undefined || day === undefined ? product : `${mode === 'sandbox' ? 'Sandbox' : 'Real'} - ${product} - ${day}`
  }, [screen, mode, day])
}
