import { Icon } from '../../../../shared/ui/Icon'
import { Spinner, STATE_ICON } from '../../../../shared/components/Pills'
import { STATE_LABEL } from '../../../../shared/lib/states'
import { STATUS_LABEL, WHO_LABEL } from '../../../../shared/lib/steps'
import type { StepStatus } from '../../../../shared/api/types'
import type { FlowModel, FlowNode, StatsCard } from './model'

const WHO_ICON = { code: 'code', agent: 'spark', person: 'person' } as const

function Mark({ status }: { status: StepStatus }) {
  if (status === 'idle') return null
  return (
    <span className="flow-mark" data-status={status} aria-hidden="true">
      {status === 'done' && <Icon name="check" strokeWidth={3} />}
      {status === 'active' && <Spinner />}
      {status === 'waiting' && <Icon name="hourglass" strokeWidth={2.4} />}
      {status === 'failed' && <Icon name="x" strokeWidth={3} />}
      {status === 'out_of_date' && <Icon name="refresh" strokeWidth={2.4} />}
    </span>
  )
}

/** One node: its title, who does it with which component, its method, where it stands, what it found, and what it checked about itself. */
function Node({ node, selected, onSelect }: { node: FlowNode; selected: boolean; onSelect: (n: number) => void }) {
  const check = node.validation ? `${node.validation.ok ? 'Passed' : 'Failed'}: ${node.validation.check}${node.validation.detail ? `. ${node.validation.detail}` : ''}` : ''
  const label = [`${node.title}.`, `${node.tag}.`, `${STATUS_LABEL[node.status]}.`, `Method: ${node.method}.`, node.sub ? `${node.sub}.` : '', check ? `${check}.` : ''].filter(Boolean).join(' ')
  const body = (
    <>
      <span className="flow-head">
        <span className="flow-who" data-who={node.who} aria-hidden="true"><Icon name={WHO_ICON[node.who]} /></span>
        <b className="flow-title">{node.title}</b>
        <Mark status={node.status} />
      </span>
      <span className="flow-tag" aria-hidden="true">{node.tag}</span>
      <span className="flow-method" aria-hidden="true">{node.method}</span>
      {node.sub && <span className="flow-sub" aria-hidden="true">{node.sub}</span>}
      {node.validation && <span className="flow-check" data-ok={node.validation.ok} aria-hidden="true">{node.validation.ok ? '✓' : '✗'} {node.validation.check}</span>}
    </>
  )
  // A node that stands for no step of the workflow has none to open in the timeline.
  if (node.step === null) return <li className="flow-node" data-who={node.who} data-status={node.status} aria-label={label}>{body}</li>
  const step = node.step
  return (
    <li className="flow-node" data-who={node.who} data-status={node.status} data-selected={selected || undefined}>
      <button type="button" aria-label={label} aria-pressed={selected} title={check || node.method} onClick={() => onSelect(step)}>{body}</button>
    </li>
  )
}

function Nodes({ nodes, selected, onSelect, label }: { nodes: FlowNode[]; selected: number | null; onSelect: (n: number) => void; label: string }) {
  return <ol className="flow-nodes" aria-label={label}>{nodes.map((n) => <Node key={n.id} node={n} selected={n.step !== null && selected === n.step} onSelect={onSelect} />)}</ol>
}

function Stats({ card }: { card: StatsCard }) {
  return (
    <div className="flow-stats">
      <p className="flow-stats-head"><b>{card.head}</b>{card.runWord && <span className="flow-run">{card.runWord}</span>}</p>
      {card.big && <p className="flow-big"><b className="num">{card.big.n}</b> {card.big.word}<span>{card.big.small}</span></p>}
      {card.legend.length > 0 && (
        <p className="flow-legend" aria-label="Checks by state">
          <span className="flow-legend-h">Checks by state</span>
          {card.legend.map((l) => <span key={l.state} className="flow-state"><Icon name={STATE_ICON[l.state]} size={12} />{STATE_LABEL[l.state]} <b className="num">{l.count}</b></span>)}
        </p>
      )}
      {card.flow && <p className="flow-line">{card.flow}</p>}
    </div>
  )
}

interface Props {
  model: FlowModel
  /** The step to mark, when one was asked for. */
  selected: number | null
  /** A step was clicked. The timeline shows it. */
  onSelect: (n: number) => void
}

/**
 * The run as slide 06 draws it: Code first, then the lead agent and its four read-only helpers, the join, the drafter, the number check and the judge
 * inside the guard, then the people who decide, the recheck that goes back to step 2 and what is remembered. Three colours: grey for Code, cream for the agents, mint for the person.
 */
export function RunFlow({ model, selected, onSelect }: Props) {
  return (
    <div className="flow" role="group" aria-label={model.aria}>
      <Stats card={model.card} />
      <section className="flow-lane" data-lane="code" aria-label="Code">
        <h3 className="flow-lane-h">Code</h3>
        <Nodes nodes={model.code} selected={selected} onSelect={onSelect} label={`Steps ${model.spans.code}, done by code`} />
      </section>
      <section className="flow-lane flow-guard" data-lane="agents" aria-label="The agents, inside the guard">
        <h3 className="flow-lane-h">Agents <span className="flow-guard-tag"><Icon name="shield" size={13} />Code · Guardrail: hooks and deny rules around steps {model.spans.guard}</span></h3>
        <div className="flow-agents">
          {model.lead && <Nodes nodes={[model.lead]} selected={selected} onSelect={onSelect} label="The lead agent" />}
          <Nodes nodes={model.helpers} selected={selected} onSelect={onSelect} label="The four read-only helpers, working in parallel" />
          <Nodes nodes={model.agents} selected={selected} onSelect={onSelect} label="Join, drafts, number check and judge" />
        </div>
      </section>
      <section className="flow-lane" data-lane="person" aria-label="A person decides, then code rechecks and remembers">
        <h3 className="flow-lane-h">A person decides</h3>
        <Nodes nodes={model.person} selected={selected} onSelect={onSelect} label={`Steps ${model.spans.person}`} />
        <p className="flow-loop">New evidence goes back to step 2, the context. At a later time the phases change.</p>
      </section>
      <p className="flow-exec" data-tone={model.exec.tone} role="status"><i aria-hidden="true" />{model.exec.text}</p>
      <p className="flow-key" aria-label="Key to the canvas">
        <span className="who" data-who="code"><Icon name="code" />{WHO_LABEL.code}</span>
        <span className="who" data-who="agent"><Icon name="spark" />{WHO_LABEL.agent}</span>
        <span className="who" data-who="person"><Icon name="person" />{WHO_LABEL.person}</span>
        <span className="dim">Click a step to find it in the timeline</span>
      </p>
    </div>
  )
}
