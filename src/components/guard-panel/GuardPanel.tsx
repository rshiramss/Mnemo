import { useEffect, useState } from 'react'
import type { ConnectionMode, GuardEvent } from '../../types'
import { Panel } from '../common/Card'
import { EmptyState } from '../common/EmptyState'
import { Icon } from '../common/Icon'
import { guardCheck } from '../../api/memory'
import { seedGuardEvents, simulateGuard } from '../../data/seed'
import { GuardCheckForm } from './GuardCheckForm'
import { GuardEventCard } from './GuardEventCard'

interface GuardPanelProps {
  repo: string
  mode: ConnectionMode
}

let counter = 0
const eventId = () => `guard-evt-${counter++}`

export function GuardPanel({ repo, mode }: GuardPanelProps) {
  const [events, setEvents] = useState<GuardEvent[]>(() => seedGuardEvents(repo))
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setEvents(seedGuardEvents(repo))
  }, [repo])

  const run = async (text: string) => {
    setBusy(true)
    const stamp = { id: eventId(), repo, query: text, at: new Date().toISOString() }
    let event: GuardEvent

    if (mode === 'live') {
      const res = await guardCheck(repo, text)
      event =
        res.ok && res.data
          ? { ...res.data, ...stamp, source: 'live' }
          : { ...simulateGuard(repo, text), ...stamp, source: 'seed' }
    } else {
      event = { ...simulateGuard(repo, text), ...stamp, source: 'seed' }
    }

    setEvents((prev) => [event, ...prev])
    setBusy(false)
  }

  const fired = events.filter((e) => e.fire).length

  return (
    <Panel
      title="Guard"
      subtitle="catches repeats & contradictions"
      icon={<Icon name="shield" />}
      bodyClassName="flex flex-col"
      actions={
        <span className="num text-[11px] text-faint">
          <span className="text-warn">{fired}</span> fired
        </span>
      }
    >
      <div className="border-b border-line/70 p-4">
        <GuardCheckForm busy={busy} onSubmit={run} />
      </div>

      <div className="scroll-slim min-h-0 flex-1 space-y-2.5 overflow-y-auto p-3">
        {events.length === 0 ? (
          <EmptyState
            title="No checks yet"
            hint="Describe what the agent is about to do — Mnemo flags it if it repeats a dead-end or breaks a locked decision."
          />
        ) : (
          events.map((e, i) => <GuardEventCard key={e.id} event={e} defaultOpen={i === 0} />)
        )}
      </div>
    </Panel>
  )
}
