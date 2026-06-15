import type { ReactNode } from 'react'

interface EmptyStateProps {
  title: string
  hint?: string
  icon?: ReactNode
}

export function EmptyState({ title, hint, icon }: EmptyStateProps) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-2 px-6 py-10 text-center">
      {icon && <div className="text-2xl text-faint">{icon}</div>}
      <p className="text-sm text-muted">{title}</p>
      {hint && <p className="max-w-xs text-xs text-faint">{hint}</p>}
    </div>
  )
}
