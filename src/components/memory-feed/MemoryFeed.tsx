import { useEffect, useMemo, useState } from 'react'
import type { ChunkType, ConnectionMode } from '../../types'
import { Panel } from '../common/Card'
import { EmptyState } from '../common/EmptyState'
import { StatusDot } from '../common/StatusDot'
import { Icon } from '../common/Icon'
import { CHUNK_TYPE_ORDER } from '../../lib/chunkMeta'
import { useChunks } from '../../hooks/useChunks'
import { useDemo } from '../../demo/useDemo'
import { ChunkCard } from './ChunkCard'
import { FeedFilters } from './FeedFilters'

interface MemoryFeedProps {
  repo: string
  mode: ConnectionMode
}

export function MemoryFeed({ repo, mode }: MemoryFeedProps) {
  const live = useChunks(repo, mode)
  const demo = useDemo()
  const [filter, setFilter] = useState<ChunkType | 'all'>('all')

  // In demo mode the feed is driven by the scripted beats, not the live hook.
  const chunks = demo.active ? demo.chunks : live.chunks
  const freshIds = demo.active ? demo.freshIds : live.freshIds
  const loading = demo.active ? false : live.loading
  const source: 'live' | 'seed' | 'demo' = demo.active ? 'demo' : live.source
  const isLiveish = source !== 'seed'

  // Reset the type filter when switching repos, so a new repo isn't hidden.
  useEffect(() => setFilter('all'), [repo])

  const counts = useMemo(() => {
    const c: Record<string, number> = {}
    for (const ch of chunks) c[ch.chunk_type] = (c[ch.chunk_type] ?? 0) + 1
    return c
  }, [chunks])

  const availableTypes = useMemo(() => CHUNK_TYPE_ORDER.filter((t) => counts[t]), [counts])

  const visible = useMemo(
    () => (filter === 'all' ? chunks : chunks.filter((c) => c.chunk_type === filter)),
    [chunks, filter],
  )

  return (
    <Panel
      title="Memory Feed"
      subtitle="captured by Mnemo, as the agent works"
      icon={<Icon name="feed" />}
      className="lg:h-full"
      bodyClassName="flex flex-col"
      actions={
        <span className="flex items-center gap-2 text-[11px] text-faint">
          <StatusDot color={isLiveish ? '#76b900' : '#ef8a6a'} live />
          <span className="num text-muted">{chunks.length}</span>
          <span className="label normal-case tracking-normal">
            {isLiveish ? 'capturing' : 'replay'}
          </span>
        </span>
      }
    >
      <div className="border-b border-line/70 px-4 pt-3">
        <FeedFilters
          available={availableTypes}
          active={filter}
          counts={counts}
          total={chunks.length}
          onChange={setFilter}
        />
      </div>

      <div className="scroll-slim max-h-[68vh] min-h-0 flex-1 space-y-2 overflow-y-auto px-3 py-3 lg:max-h-none">
        {demo.active && demo.toast && (
          <div className="flex animate-rise items-center gap-2 rounded-lg border border-warn/30 bg-warn/[0.07] px-3 py-2 text-[12px] text-warn">
            <StatusDot color="#ef8a6a" />
            {demo.toast}
          </div>
        )}
        {loading && chunks.length === 0 ? (
          <EmptyState title="Connecting to the memory plane…" />
        ) : demo.active && chunks.length === 0 ? (
          <EmptyState
            title="Session starting — Mnemo is listening…"
            hint="Press → to step through what gets captured."
          />
        ) : visible.length === 0 ? (
          <EmptyState
            title="Nothing under this filter"
            hint="Mnemo captures decisions, dead-ends, conventions and more as the agent works."
          />
        ) : (
          visible.map((chunk) => (
            <ChunkCard key={chunk.id} chunk={chunk} fresh={freshIds.has(chunk.id)} />
          ))
        )}
      </div>
    </Panel>
  )
}
