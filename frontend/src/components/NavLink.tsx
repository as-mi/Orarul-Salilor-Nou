import type { ReactNode } from 'react'

export function NavLink({
  icon,
  label,
  active,
  collapsed,
  href = '#',
}: {
  icon: ReactNode
  label: string
  active?: boolean
  collapsed?: boolean
  href?: string
}) {
  return (
    <a
      href={href}
      aria-current={active ? 'page' : undefined}
      title={collapsed ? label : undefined}
      className={`group flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium transition-colors ${
        active
          ? 'bg-surface-2 text-accent'
          : 'text-ink-muted hover:bg-surface-2/60 hover:text-ink'
      } ${collapsed ? 'justify-center px-0' : ''}`}
    >
      <span className="flex h-5 w-5 shrink-0 items-center justify-center">{icon}</span>
      {!collapsed && <span className="truncate">{label}</span>}
      {active && !collapsed && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-accent" />}
    </a>
  )
}
