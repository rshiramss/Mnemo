import type { ChunkType } from '../../types'
import { colorFor, metaFor } from '../../lib/chunkMeta'

interface ChunkTypeBadgeProps {
  type: ChunkType
}

/** A quiet type marker: a small tone dot + the label. No box, no glyph. */
export function ChunkTypeBadge({ type }: ChunkTypeBadgeProps) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className="inline-block h-1.5 w-1.5 rounded-full"
        style={{ backgroundColor: colorFor(type) }}
      />
      <span className="font-mono text-[11px] font-medium uppercase tracking-wide text-muted">
        {metaFor(type).label}
      </span>
    </span>
  )
}
