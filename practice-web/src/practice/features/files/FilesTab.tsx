import { useEffect, useState } from 'react'
import { api } from '../../../shared/api'
import type { FileEntry } from '../../../shared/api/types'
import { Icon } from '../../../shared/ui/Icon'
import { Empty, ErrorState, Skeleton } from '../../../shared/ui/ui'
import { num } from '../../../shared/lib/format'
import { displayPath } from '../../../shared/lib/paths'
import { useAsync } from '../../../shared/hooks/useAsync'
import { FileView } from './FileView'
import { PRACTICE_FILE } from './practice'
import { ResetPractice } from './ResetPractice'

/** A file and a line to open: where a citation points. */
export interface FileTarget {
  file: string
  line: number | null
}

/** The file a citation names, whether it wrote `borrow_check.csv` or `inputs/practice/borrow_check.csv`. */
export function findFile(files: FileEntry[], name: string): string | null {
  const wanted = displayPath(name)
  return files.find((f) => f.path === wanted || wanted.endsWith(`/${f.path}`))?.path ?? null
}

const size = (f: FileEntry) => (f.kind === 'csv' ? `${num(f.rows)} × ${num(f.columns)}` : `${num(f.lines)} lines`)

/**
 * The input files of the day, exactly as the checks read them. On the practice morning the borrow data can be changed one cell at a time,
 * and put back as it came.
 */
export function FilesTab({ scenario, practice, target }: { scenario: string; practice: boolean; target: FileTarget | null }) {
  const files = useAsync(() => api.listFiles(scenario), [scenario])
  const list = files.data?.files ?? []
  const [picked, setPicked] = useState<string | null>(null)
  const [version, setVersion] = useState(0)
  useEffect(() => setPicked(null), [target, scenario])

  const named = target ? findFile(list, target.file) : null
  const current = picked ?? named ?? list.find((f) => f.path === PRACTICE_FILE)?.path ?? list[0]?.path ?? null
  const editable = practice && current === PRACTICE_FILE

  return (
    <div className="stack">
      {practice && current === PRACTICE_FILE ? (
        <div className="tab-note">
          <span>This is the practice morning's borrow data, exactly as the checks read it. You can change it: click a cell, then run the checks again. Every other file is read only.</span>
          <ResetPractice scenario={scenario} onDone={() => setVersion((v) => v + 1)} />
        </div>
      ) : practice ? (
        <p className="tab-note">These are the practice morning's files, exactly as the checks read them. Only <b className="mono">{PRACTICE_FILE}</b>, the borrow data, can be changed here.</p>
      ) : (
        <p className="tab-note">These are the day's input files, exactly as the checks read them. You can look at them here but not change them.</p>
      )}
      {files.status === 'loading' && !files.data && <Skeleton lines={8} />}
      {files.status === 'error' && <ErrorState message={files.error ?? ''} onRetry={files.reload} />}
      {files.status === 'ready' && !current && <Empty icon="file" title="This day has no files">Check that the inputs folder is there.</Empty>}
      {current && (
        <div className="files">
          <ul className="filelist" aria-label="Files of this day">
            {list.map((f) => (
              <li key={f.path}>
                <button type="button" aria-current={f.path === current ? 'true' : undefined} onClick={() => setPicked(f.path)}>
                  <Icon name={f.kind === 'csv' ? 'table' : 'file'} />
                  <span className="mono truncate" title={f.path}>{f.path}</span>
                  <span className="dim xs num nowrap">{size(f)}</span>
                </button>
              </li>
            ))}
          </ul>
          <FileView key={`${current}-${version}`} scenario={scenario} path={current} line={current === named ? target?.line ?? null : null} editable={editable} />
        </div>
      )}
    </div>
  )
}
