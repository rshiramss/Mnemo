import type { GuardEvidence } from '../../types'
import { SIM_GATE, JUDGE_CONF_GATE } from '../../api/config'
import { fmtPct } from '../../lib/format'
import { MatchRow } from './SimilarityBar'

interface EvidenceListProps {
  evidence: GuardEvidence
}

export function EvidenceList({ evidence }: EvidenceListProps) {
  const matches = evidence.matches ?? []
  const gate = evidence.sim_gate ?? SIM_GATE
  const judgeGate = evidence.judge_conf_gate ?? JUDGE_CONF_GATE
  const judge = evidence.judge_confidence
  const nli = evidence.nli_score

  return (
    <div className="space-y-3">
      {/* Pipeline readout — one inline line, no chips */}
      <div className="num flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-faint">
        <span>
          sim gate <span className="text-muted">{gate.toFixed(2)}</span>
        </span>
        {judge !== null && judge !== undefined && (
          <>
            <span className="text-line-2">·</span>
            <span>
              judge{' '}
              <span style={{ color: judge >= judgeGate ? '#93d717' : '#ef8a6a' }}>{fmtPct(judge)}</span>
            </span>
          </>
        )}
        {nli !== null && nli !== undefined && (
          <>
            <span className="text-line-2">·</span>
            <span>
              nli <span className="text-muted">{fmtPct(nli)}</span>
            </span>
          </>
        )}
        {evidence.rate_limited && (
          <>
            <span className="text-line-2">·</span>
            <span className="text-warn">rate-limited</span>
          </>
        )}
      </div>

      {matches.length > 0 ? (
        <div className="divide-y divide-line/70">
          {matches.map((m) => (
            <div key={m.id} className="py-2.5 first:pt-0 last:pb-0">
              <MatchRow match={m} gate={gate} />
            </div>
          ))}
        </div>
      ) : (
        <p className="text-[12px] text-faint">No chunk crossed the similarity gate.</p>
      )}
    </div>
  )
}
