import type { UserInfo } from '../lib/api'
import {
  AccountIcon,
  CalendarIcon,
  CapIcon,
  ChevronIcon,
  HomeIcon,
  PeopleIcon,
  RoomIcon,
} from './icons'
import { NavLink } from './NavLink'
import asmiLogo from '../assets/asmi.png'

const NAV = [
  { href: '#', label: 'Prima pagină', icon: <HomeIcon className="h-5 w-5" /> },
  { href: '#', label: 'Grupe', icon: <PeopleIcon className="h-5 w-5" /> },
  { href: '#', label: 'Săli', icon: <RoomIcon className="h-5 w-5" /> },
  { href: '#', label: 'Profesori', icon: <AccountIcon className="h-5 w-5" /> },
  { href: '#', label: 'Tutoriate', icon: <CapIcon className="h-5 w-5" /> },
  { href: '#', label: 'Calendar ASMI', icon: <CalendarIcon className="h-5 w-5" /> },
]

export function Sidebar({
  user,
  collapsed,
  onToggle,
  mobileOpen,
  onCloseMobile,
}: {
  user: UserInfo | null
  collapsed: boolean
  onToggle: () => void
  mobileOpen: boolean
  onCloseMobile: () => void
}) {
  return (
    <aside
      className={`fixed inset-y-0 left-0 z-50 flex w-[264px] flex-col border-r border-line bg-surface transition-transform md:static md:z-auto ${
        mobileOpen ? 'translate-x-0' : '-translate-x-full'
      } md:translate-x-0 ${collapsed ? 'md:w-[76px]' : 'md:w-[264px]'}`}
    >
      {/* marca */}
      <div className="flex h-14 shrink-0 items-center gap-3 border-b border-line px-4">
        <img src={asmiLogo} alt="ASMI" className="h-9 w-9 shrink-0" />
        {!collapsed && (
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold text-ink">Orarul Sălilor</div>
            <div className="font-mono text-[0.79rem] text-ink-muted">
              <span className="text-accent">asmi@orar</span>:~$
              <span className="cursor-blink text-accent">▊</span>
            </div>
          </div>
        )}
      </div>

      {/* navigare */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Navigare principală">
        {NAV.map((item, i) => (
          <NavLink
            key={item.label}
            icon={item.icon}
            label={item.label}
            active={i === 0}
            collapsed={collapsed}
            href={item.href}
          />
        ))}
      </nav>

      {/* zona de jos: cont + colaps */}
      <div className="border-t border-line px-3 py-3">
        <div className="mb-2">
          {user ? (
            <div className={`flex items-center rounded-md bg-surface-2/60 py-2.5 ${collapsed ? 'justify-center px-0' : 'gap-2 px-3'}`}>
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-navy text-xs font-semibold text-accent">
                {user.nume.slice(0, 1).toUpperCase()}
              </span>
              {!collapsed && (
                <div className="min-w-0">
                  <div className="truncate text-xs font-medium text-ink">{user.nume}</div>
                  <div className="truncate font-mono text-[0.72rem] text-ink-muted">{user.email}</div>
                </div>
              )}
            </div>
          ) : (
            <a
              href="/auth/login"
              title={collapsed ? 'Conectează-te' : undefined}
              className={`flex items-center rounded-md bg-surface-2/60 py-2.5 text-xs font-medium text-ink-muted hover:text-accent ${collapsed ? 'justify-center px-0' : 'gap-2 px-3'}`}
            >
              <AccountIcon className="h-5 w-5 shrink-0" />
              {!collapsed && <span>Conectează-te</span>}
            </a>
          )}
        </div>
        <button
          type="button"
          onClick={onToggle}
          className="hidden w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-ink-muted hover:bg-surface-2/60 hover:text-ink md:flex"
          aria-pressed={collapsed}
          title={collapsed ? 'Extinde meniul' : 'Strânge meniul'}
        >
          <span className={`flex h-5 w-5 shrink-0 items-center justify-center transition-transform ${collapsed ? 'rotate-180' : ''}`}>
            <ChevronIcon className="h-5 w-5" />
          </span>
          {!collapsed && <span>Strânge meniul</span>}
        </button>
      </div>

      <button
        type="button"
        onClick={onCloseMobile}
        className="absolute right-3 top-3 rounded-md p-1.5 text-ink-muted hover:text-ink md:hidden"
        aria-label="Închide meniul"
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" className="h-5 w-5" aria-hidden="true">
          <path d="M6 6l12 12M18 6 6 18" />
        </svg>
      </button>
    </aside>
  )
}
