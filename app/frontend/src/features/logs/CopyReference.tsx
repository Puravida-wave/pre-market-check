import { Button } from '@shared/ui/ui'
import { useState } from 'react'

/** Copy a row's reference to the clipboard, and say whether it was copied. A row with no reference has nothing to copy, and says so. */
export function CopyReference({ reference }: { reference: string | null }) {
  const [said, setSaid] = useState<string | null>(null)
  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      setSaid('Copied.')
    } catch {
      setSaid('The browser did not let the page copy it.')
    }
  }
  return (
    <>
      <Button
        className="dx-lg-copy"
        unavailable={reference === null}
        why="This row has no reference to copy."
        onClick={() => {
          if (reference !== null) void copy(reference)
        }}
      >
        Copy reference
      </Button>
      {said !== null && <span className="dx-lg-said" role="status">{said}</span>}
    </>
  )
}
