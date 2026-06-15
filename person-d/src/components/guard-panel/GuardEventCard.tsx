import type { GuardEvent } from '../../types'
import { timeAgo } from '../../lib/format'
import { Icon } from '../common/Icon'
import { EvidenceList } from './EvidenceList'

interface GuardEventCardProps {
  event: GuardEvent
  defaultOpen?: boolean
}

export function GuardEventCard({ event, defaultOpen = false }: GuardEventCardProps) {
  const { fire } = event
  const accent = fire ? '#ef8a6a' : '#76b900'

  return (
    <article
      className="animate-rise rounded-lg p-3"
      style={{
        backgroundColor: fire ? 'rgba(239,138,106,0.08)' : 'rgba(21,25,22,0.7)',
        boxShadow: fire
          ? 'inset 3px 0 0 #ef8a6a, 0 0 0 1px rgba(239,138,106,0.25)'
          : 'inset 2px 0 0 #76b900',
      }}
    >
      <div className="flex items-center justify-between gap-2">
        <span
          className={`flex items-center gap-1.5 text-[12px] font-semibold ${
            fire ? 'uppercase tracking-wide' : ''
          }`}
          style={{ color: accent }}
        >
          <Icon name={fire ? 'alert' : 'check'} size={14} />
          {fire ? 'guard fired' : 'cleared'}
        </span>
        <span className="num flex items-center gap-2 text-[10.5px] text-faint">
          {event.source === 'seed' && <span className="label normal-case tracking-normal">seed</span>}
          {timeAgo(event.at)}
        </span>
      </div>

      <p className="mt-1.5 font-mono text-[11px] italic leading-relaxed text-faint">“{event.query}”</p>
      <p className="mt-1.5 text-[13px] leading-relaxed text-text">{event.reason}</p>

      {(defaultOpen || fire) && (
        <div className="mt-3 border-t border-line/70 pt-3">
          <EvidenceList evidence={event.evidence} />
        </div>
      )}
    </article>
  )
}
