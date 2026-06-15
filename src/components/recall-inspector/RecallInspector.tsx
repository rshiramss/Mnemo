import { useEffect, useState } from 'react'
import type { ConnectionMode, DataSource } from '../../types'
import { Panel } from '../common/Card'
import { EmptyState } from '../common/EmptyState'
import { Icon } from '../common/Icon'
import { recall } from '../../api/memory'
import { simulateRecallBlock } from '../../data/seed'
import { QueryBar } from './QueryBar'
import { RecallBlock } from './RecallBlock'

interface RecallInspectorProps {
  repo: string
  mode: ConnectionMode
}

const DEMO_QUERY = 'How should I handle a failed payment webhook?'

export function RecallInspector({ repo, mode }: RecallInspectorProps) {
  const [block, setBlock] = useState('')
  const [source, setSource] = useState<DataSource>('seed')
  const [busy, setBusy] = useState(false)
  const [ran, setRan] = useState(false)

  useEffect(() => {
    setBlock(simulateRecallBlock(repo, DEMO_QUERY))
    setSource('seed')
    setRan(false)
  }, [repo])

  const run = async (text: string) => {
    setBusy(true)
    setRan(true)
    if (mode === 'live') {
      const res = await recall(repo, text)
      if (res.ok && res.data && typeof res.data.block === 'string' && res.data.block.trim()) {
        setBlock(res.data.block)
        setSource('live')
        setBusy(false)
        return
      }
    }
    setBlock(simulateRecallBlock(repo, text))
    setSource('seed')
    setBusy(false)
  }

  const empty = !block.trim()

  return (
    <Panel
      title="Recall Inspector"
      subtitle="what the model is fed each turn"
      icon={<Icon name="recall" />}
      bodyClassName="flex flex-col"
      actions={
        <span className="num text-[11px] text-faint">{source === 'live' ? '/recall' : 'seed'}</span>
      }
    >
      <div className="border-b border-line/70 p-4">
        <QueryBar busy={busy} initial={DEMO_QUERY} onSubmit={run} />
      </div>

      <div className="scroll-slim min-h-0 flex-1 overflow-y-auto p-3">
        {empty ? (
          ran ? (
            <EmptyState
              title="Empty recall block"
              hint="No active memory crossed the recall threshold for this query."
            />
          ) : (
            <EmptyState title="Run a recall to see the injected memory." />
          )
        ) : (
          <div className="space-y-2.5">
            <p className="px-1 text-[11.5px] leading-relaxed text-faint">
              The proxy prepends this to the model's request before it generates — invisible to the
              agent, refreshed every turn.
            </p>
            <RecallBlock block={block} />
          </div>
        )}
      </div>
    </Panel>
  )
}
