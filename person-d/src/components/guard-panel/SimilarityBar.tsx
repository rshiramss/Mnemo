import type { Match } from '../../types'
import { ChunkTypeBadge } from '../memory-feed/ChunkTypeBadge'
import { ScoreBar } from '../common/ScoreBar'
import { fmtScore } from '../../lib/format'

interface MatchRowProps {
  match: Match
  gate: number
}

/** One piece of guard evidence — a matched chunk and its similarity vs gate. */
export function MatchRow({ match, gate }: MatchRowProps) {
  const passed = match.similarity >= gate
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2">
        <ChunkTypeBadge type={match.chunk_type} />
        <span
          className="num text-[12px] font-semibold"
          style={{ color: passed ? '#93d717' : '#ef8a6a' }}
        >
          {fmtScore(match.similarity)}
        </span>
      </div>
      <p className="line-clamp-2 text-[12px] leading-relaxed text-muted">{match.content}</p>
      <ScoreBar value={match.similarity} gate={gate} />
    </div>
  )
}
