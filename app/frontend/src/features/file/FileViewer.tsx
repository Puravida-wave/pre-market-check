import { createContext, useContext, useState, type ReactNode } from 'react'
import { FileDialog } from './FileDialog'

/** A line of a file of a day, or the file as a whole when `line` is null. `day` is the day of the data that cites it, so the file is that day's. */
export interface FileTarget {
  day: string
  file: string
  line: number | null
}

const OpenFile = createContext<((target: FileTarget) => void) | null>(null)

/**
 * Holds the file that is open, and draws it in a drawer beside the page, read only. It stands once, in the page's frame, and every screen opens a file
 * through `useOpenFile`.
 */
export function FileViewerProvider({ children }: { children: ReactNode }) {
  const [target, setTarget] = useState<FileTarget | null>(null)
  return (
    <OpenFile value={setTarget}>
      {children}
      <FileDialog target={target} onClose={() => setTarget(null)} />
    </OpenFile>
  )
}

/** Opens a file and line of a day, as they arrived. */
export function useOpenFile(): (target: FileTarget) => void {
  const open = useContext(OpenFile)
  if (open === null) throw new Error('useOpenFile was called outside a FileViewerProvider: the page frame provides it.')
  return open
}
