import type { ReactNode } from 'react'

/* `collapsed` contează doar de la md în sus: pe telefon meniul e mereu complet. */
export function NavLink({
  icon,
  label,
  active,
  collapsed,
  href = '#',
  onClick,
}: {
  icon: ReactNode
  label: string
  active?: boolean
  collapsed?: boolean
  href?: string
  onClick?: () => void
}) {
  return (
    <a
      href={href}
      onClick={onClick}
      aria-current={active ? 'page' : undefined}
      title={collapsed ? label : undefined}
      aria-label={label}
      className={`flex min-h-11 items-center gap-3 px-3 py-2.5 text-sm font-medium ${
        active
          ? 'pixel-frame-flat bg-accent font-semibold text-void [--px-c:var(--color-accent-strong)]'
          : 'text-ink-muted hover:bg-surface-2 hover:text-ink'
      } ${collapsed ? 'md:justify-center md:px-0' : ''}`}
    >
      <span className="flex h-4 w-4 shrink-0 items-center justify-center">{icon}</span>
      <span className={`truncate ${collapsed ? 'md:hidden' : ''}`}>{label}</span>
      {active && (
        <span
          aria-hidden="true"
          className={`pixel-bob ml-auto h-[6px] w-[6px] shrink-0 bg-void ${collapsed ? 'md:hidden' : ''}`}
        />
      )}
    </a>
  )
}
