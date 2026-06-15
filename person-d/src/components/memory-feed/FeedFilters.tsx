import type { ChunkType } from '../../types'
import { colorFor, metaFor } from '../../lib/chunkMeta'

interface FeedFiltersProps {
  available: ChunkType[]
  active: ChunkType | 'all'
  counts: Record<string, number>
  total: number
  onChange: (t: ChunkType | 'all') => void
}

/** Quiet text toggles — active gets the tone colour, inactive stays faint. */
export function FeedFilters({ available, active, counts, total, onChange }: FeedFiltersProps) {
  return (
    <div className="scroll-slim flex items-center gap-4 overflow-x-auto">
      <Toggle label="all" count={total} active={active === 'all'} onClick={() => onChange('all')} />
      {available.map((t) => (
        <Toggle
          key={t}
          label={metaFor(t).label}
          count={counts[t] ?? 0}
          color={colorFor(t)}
          active={active === t}
          onClick={() => onChange(t)}
        />
      ))}
    </div>
  )
}

function Toggle({
  label,
  count,
  active,
  color,
  onClick,
}: {
  label: string
  count: number
  active: boolean
  color?: string
  onClick: () => void
}) {
  return (
    <button
      onClick={onClick}
      className="group flex shrink-0 items-center gap-1.5 whitespace-nowrap pb-1.5 font-mono text-[11px] uppercase tracking-wide transition-colors"
      style={{
        color: active ? (color ?? '#e7ece6') : '#69746a',
        borderBottom: `1.5px solid ${active ? (color ?? '#76b900') : 'transparent'}`,
      }}
    >
      {label}
      <span className="num text-[10px] opacity-60 group-hover:opacity-100">{count}</span>
    </button>
  )
}
