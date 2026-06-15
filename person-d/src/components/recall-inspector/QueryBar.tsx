import { useState } from 'react'

interface QueryBarProps {
  busy: boolean
  initial: string
  onSubmit: (text: string) => void
}

export function QueryBar({ busy, initial, onSubmit }: QueryBarProps) {
  const [text, setText] = useState(initial)

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    const t = text.trim()
    if (t) onSubmit(t)
  }

  return (
    <form onSubmit={submit} className="flex items-center gap-2">
      <input
        value={text}
        onChange={(e) => setText(e.target.value)}
        spellCheck={false}
        placeholder="the agent's current turn…"
        className="field min-w-0 flex-1 font-mono text-[12px]"
      />
      <button type="submit" disabled={busy} className="btn-primary shrink-0">
        {busy ? 'recalling…' : 'recall'}
      </button>
    </form>
  )
}
