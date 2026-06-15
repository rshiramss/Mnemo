import { useState } from 'react'
import { DEMO_GUARD_QUERY } from '../../data/seed'
import { Icon } from '../common/Icon'

interface GuardCheckFormProps {
  busy: boolean
  onSubmit: (text: string) => void
}

export function GuardCheckForm({ busy, onSubmit }: GuardCheckFormProps) {
  const [text, setText] = useState(DEMO_GUARD_QUERY)

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    const t = text.trim()
    if (t) onSubmit(t)
  }

  return (
    <form onSubmit={submit} className="space-y-2.5">
      <label className="label flex items-center gap-1.5">
        agent intent
        <Icon name="arrow-right" size={12} className="text-line-2" />
        <span className="normal-case tracking-normal">POST /guard/check</span>
      </label>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={3}
        spellCheck={false}
        placeholder="What is the agent about to do?"
        className="field scroll-slim resize-none font-mono text-[12px] leading-relaxed"
      />
      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => setText(DEMO_GUARD_QUERY)}
          className="btn-ghost flex items-center gap-1.5"
        >
          <Icon name="reset" size={13} />
          demo intent
        </button>
        <button type="submit" disabled={busy} className="btn-primary">
          {busy ? 'checking…' : 'run guard check'}
        </button>
      </div>
    </form>
  )
}
