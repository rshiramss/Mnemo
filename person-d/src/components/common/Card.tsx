import type { ReactNode } from 'react'

interface PanelProps {
  title: string
  subtitle?: string
  icon?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
  bodyClassName?: string
  style?: React.CSSProperties
}

/** The standard surface for each of the three behaviours. */
export function Panel({
  title,
  subtitle,
  icon,
  actions,
  children,
  className = '',
  bodyClassName = '',
  style,
}: PanelProps) {
  return (
    <section className={`panel ${className}`} style={style}>
      <header className="panel-head border-b border-line/70">
        <div className="flex min-w-0 items-center gap-3">
          {icon && (
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-line bg-surface-2 text-accent">
              {icon}
            </span>
          )}
          <div className="min-w-0">
            <h2 className="text-[13px] font-semibold leading-tight tracking-tight text-text">
              {title}
            </h2>
            {subtitle && <p className="label mt-0.5 truncate normal-case tracking-normal">{subtitle}</p>}
          </div>
        </div>
        {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
      </header>
      <div className={`min-h-0 flex-1 ${bodyClassName}`}>{children}</div>
    </section>
  )
}
