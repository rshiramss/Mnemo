import type { Chunk } from '../../types'
import { colorFor } from '../../lib/chunkMeta'
import { shortId, timeAgo } from '../../lib/format'
import { ChunkTypeBadge } from './ChunkTypeBadge'

interface ChunkCardProps {
  chunk: Chunk
  fresh?: boolean
}

export function ChunkCard({ chunk, fresh = false }: ChunkCardProps) {
  const superseded = chunk.status === 'superseded'
  const rule = superseded ? '#2c352d' : colorFor(chunk.chunk_type)

  return (
    <article
      className={`relative rounded-lg bg-surface-2/70 py-3 pl-3.5 pr-3 transition-colors hover:bg-surface-2 ${
        fresh ? 'animate-rise' : ''
      } ${superseded ? 'opacity-55' : ''}`}
      style={{ boxShadow: `inset 2px 0 0 ${rule}` }}
    >
      {fresh && <span className="pointer-events-none absolute inset-0 rounded-lg animate-flash" />}

      <div className="mb-1.5 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <ChunkTypeBadge type={chunk.chunk_type} />
          {superseded && <span className="label normal-case tracking-normal">· superseded</span>}
        </div>
        <span className="num shrink-0 text-[11px] text-faint">{timeAgo(chunk.created_at)}</span>
      </div>

      <p
        className={`text-[13.5px] leading-relaxed text-balance ${
          superseded ? 'text-muted line-through decoration-faint/30' : 'text-text'
        }`}
      >
        {chunk.content}
      </p>

      <div className="mt-2 flex items-center gap-2 font-mono text-[10.5px] text-faint">
        {chunk.created_by && <span className="text-muted">@{chunk.created_by}</span>}
        {chunk.session_id && (
          <>
            <span className="text-line-2">·</span>
            <span>{chunk.session_id}</span>
          </>
        )}
        {chunk.topic_key && (
          <>
            <span className="text-line-2">·</span>
            <span className="text-accent/70" title="topic_key — chunks sharing this supersede each other">
              {chunk.topic_key}
            </span>
          </>
        )}
        <span className="ml-auto opacity-50">{shortId(chunk.id)}</span>
      </div>

      {chunk.topic_tags.length > 0 && (
        <div className="mt-1.5 font-mono text-[10.5px] text-faint/80">
          {chunk.topic_tags.map((t) => `#${t}`).join('  ')}
        </div>
      )}
    </article>
  )
}
