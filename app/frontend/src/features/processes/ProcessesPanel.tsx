import { useState } from 'react'
import { useProcess, useProcesses } from '../../api/processes'
import { usePanels } from '../../app/layout/panels'
import { DetailPanel } from '../../components/DetailPanel'
import { ReadingLine } from '../../components/ReadingLine'
import { keyedTexts } from '../../lib/rowKeys'
import { ProcessList } from './ProcessList'
import { ProcessView } from './ProcessView'
import './processes.css'

const NOTHING_YET = 'The App has not started anything yet.'

/**
 * The processes the App started, in a panel from the right over any screen: the list first, newest first, and one of them, with everything it printed,
 * in the same panel when its item is pressed (a panel never opens inside another). It is read every second while any runs and every 10 seconds
 * otherwise, and the one on show every second while it runs. It stands once, in the page's frame, and is open when the page's panels say so.
 */
export function ProcessesPanel() {
  const { processes: shown, openProcesses, closeProcesses } = usePanels()
  const list = useProcesses()
  const id = shown?.id ?? null
  const detail = useProcess(id)
  const [cameFrom, setCameFrom] = useState<string | null>(null)
  const title = id === null ? 'Processes' : (detail.data?.title ?? list.data?.processes.find((one) => one.id === id)?.title ?? 'This process')
  return (
    <DetailPanel open={shown !== null} onClose={closeProcesses} title={title}>
      {shown !== null && id !== null && <ProcessView detail={detail} onBack={() => openProcesses()} />}
      {shown !== null && id === null && (
        <>
          <ReadingLine query={list} what="the processes" />
          {list.data !== undefined && keyedTexts(list.data.problems.map((problem) => problem.sentence)).map((problem) => (
            <p key={problem.key} className="dx-unread">{problem.text}</p>
          ))}
          {list.data !== undefined && list.data.processes.length === 0 && <p className="dx-none">{NOTHING_YET}</p>}
          {list.data !== undefined && list.data.processes.length > 0 && (
            <ProcessList
              processes={list.data.processes}
              cameFrom={cameFrom}
              onPick={(picked) => {
                setCameFrom(picked)
                openProcesses(picked)
              }}
            />
          )}
        </>
      )}
    </DetailPanel>
  )
}
