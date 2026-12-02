import type { Visual as Data } from '../../../happened/visuals'
import type { FileTarget } from '../../files/FilesTab'
import { AlertsVisual } from './AlertsVisual'
import { DayVisual } from './DayVisual'
import { InstructionsVisual } from './InstructionsVisual'
import { LayersVisual } from './LayersVisual'
import { LondonVisual } from './LondonVisual'
import { RatioVisual } from './RatioVisual'
import { RunsVisual } from './RunsVisual'
import { ChangeVisual, ScoreVisual } from './ScoreVisual'

/** The evidence picture of a chapter. Which one it is follows from its data. */
export function Visual({ data, onOpenFile }: { data: Data; onOpenFile: (target: FileTarget) => void }) {
  switch (data.kind) {
    case 'alerts': return <AlertsVisual data={data} />
    case 'day': return <DayVisual data={data} />
    case 'ratio': return <RatioVisual data={data} />
    case 'instructions': return <InstructionsVisual data={data} onOpenFile={onOpenFile} />
    case 'layers': return <LayersVisual data={data} />
    case 'london': return <LondonVisual data={data} onOpenFile={onOpenFile} />
    case 'score': return <ScoreVisual data={data} />
    case 'change': return <ChangeVisual data={data} />
    case 'runs': return <RunsVisual data={data} />
  }
}
