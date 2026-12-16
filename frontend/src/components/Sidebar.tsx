import type { UserInfo } from '../lib/api'
import {
  AccountIcon,
  CalendarIcon,
  CapIcon,
  ChevronIcon,
  CloseIcon,
  GridIcon,
  HomeIcon,
  PeopleIcon,
  RoomIcon,
  SettingsIcon,
} from './icons'
import { NavLink } from './NavLink'
import asmiLogo from '../assets/asmi.png'
import { linkRuta, type Pagina } from '../lib/ruta'

/* `pagini`: rutele în care linkul e cel activ; `logat`: apare doar pentru cei conectați */
const NAV: { href: string; label: string; icon: JSX.Element; pagini: Pagina[]; logat?: boolean }[] = [
  { href: linkRuta('acasa'), label: 'Prima pagină', icon: <HomeIcon className="h-4 w-4" />, pagini: ['acasa'] },
  { href: linkRuta('orarul-meu'), label: 'Orarul meu', icon: <GridIcon className="h-4 w-4" />, pagini: ['orarul-meu'], logat: true },
  { href: linkRuta('grupe'), label: 'Grupe', icon: <PeopleIcon className="h-4 w-4" />, pagini: ['grupe', 'grupa'] },
  { href: linkRuta('sali'), label: 'Săli', icon: <RoomIcon className="h-4 w-4" />, pagini: ['sali', 'sala', 'libere'] },
  { href: linkRuta('profesori'), label: 'Profesori', icon: <AccountIcon className="h-4 w-4" />, pagini: ['profesori', 'profesor'] },
  { href: linkRuta('tutoriate'), label: 'Tutoriate', icon: <CapIcon className="h-4 w-4" />, pagini: ['tutoriate'] },
  { href: linkRuta('calendar'), label: 'Calendar ASMI', icon: <CalendarIcon className="h-4 w-4" />, pagini: ['calendar'] },
]

/* `collapsed` se aplică doar de la md în sus (clase md:*). Pe telefon sidebar-ul
   e un sertar și apare mereu complet, cu etichete. */
export function Sidebar({
  user,
  ruta,
  collapsed,
  onToggle,
  onToggleAdmin,
  adminOpen,
  mobileOpen,
  onCloseMobile,
}: {
  user: UserInfo | null
  ruta: Pagina | null
  collapsed: boolean
  onToggle: () => void
  onToggleAdmin: () => void
  adminOpen: boolean
  mobileOpen: boolean
  onCloseMobile: () => void
}) {
  const row = collapsed ? 'md:justify-center md:px-0' : ''
  const text = collapsed ? 'md:hidden' : ''

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-50 flex w-[264px] max-w-[85vw] shrink-0 flex-col border-r-[3px] border-line bg-surface md:static md:z-auto md:max-w-none ${
        mobileOpen ? 'translate-x-0' : 'max-md:invisible -translate-x-full'
      } md:translate-x-0 ${collapsed ? 'md:w-[76px]' : ''}`}
    >
      {/* marca */}
      <div className="flex h-14 shrink-0 items-center gap-3 border-b-[3px] border-line px-4">
        <img src={asmiLogo} alt="ASMI" className="h-9 w-9 shrink-0" />
        <div className={`min-w-0 pr-10 md:pr-0 ${text}`}>
          <div className="hud truncate text-ink">Orarul Sălilor</div>
        </div>
      </div>

      {/* navigare */}
      <nav className="flex-1 space-y-2 overflow-y-auto px-3 py-4" aria-label="Navigare principală">
        {NAV.filter((item) => !item.logat || user).map((item) => (
          <NavLink
            key={item.label}
            icon={item.icon}
            label={item.label}
            active={ruta !== null && item.pagini.includes(ruta)}
            collapsed={collapsed}
            href={item.href}
            onClick={onCloseMobile}
          />
        ))}
      </nav>

      {/* zona de jos: cont + colaps. Înălțimi fixe, ca linia de sus a zonei să
          stea în același loc și cu meniul strâns, și cu el extins. */}
      <div className="shrink-0 border-t-[3px] border-line p-3">
        {user ? (
          <div className={`flex h-14 items-center gap-3 bg-surface-2 px-3 ${row}`}>
            <span className="pixel-frame-flat flex h-7 w-7 shrink-0 items-center justify-center bg-navy font-display text-lg leading-none text-accent [--px-c:var(--color-accent)]">
              {user.nume.slice(0, 1).toUpperCase()}
            </span>
            <div className={`min-w-0 ${text}`}>
              <div className="truncate text-xs font-semibold text-ink">{user.nume}</div>
              <div className="truncate font-mono text-sm leading-none text-ink-muted">{user.email}</div>
            </div>
          </div>
        ) : (
          <a
            href="/auth/login"
            title={collapsed ? 'Conectează-te' : undefined}
            aria-label="Conectează-te"
            className={`flex h-14 items-center gap-3 bg-surface-2 px-3 text-xs font-medium text-ink-muted hover:text-gold ${row}`}
          >
            <AccountIcon className="h-4 w-4 shrink-0" />
            <span className={text}>Conectează-te</span>
          </a>
        )}
        <button
          type="button"
          onClick={onToggle}
          className={`mt-3 hidden h-11 w-full items-center gap-3 px-3 text-sm font-medium text-ink-muted hover:bg-surface-2 hover:text-ink md:flex ${row}`}
          aria-expanded={!collapsed}
          aria-label={collapsed ? 'Extinde meniul' : 'Strânge meniul'}
          title={collapsed ? 'Extinde meniul' : undefined}
        >
          <ChevronIcon className={`h-4 w-4 shrink-0 ${collapsed ? '' : 'rotate-180'}`} />
          <span className={text}>Strânge meniul</span>
        </button>
        {user?.are_panou && (
          <button
            type="button"
            onClick={onToggleAdmin}
            aria-pressed={adminOpen}
            aria-label="Panou admin"
            title={collapsed ? 'Panou admin' : undefined}
            className={`mt-3 flex h-11 w-full items-center gap-3 px-3 text-sm font-medium hover:bg-surface-2 hover:text-gold md:mt-1 ${row} ${adminOpen ? 'bg-surface-2 text-gold' : 'text-ink-muted'}`}
          >
            <SettingsIcon className="h-4 w-4 shrink-0" />
            <span className={text}>Panou admin</span>
          </button>
        )}
      </div>

      <button
        type="button"
        onClick={onCloseMobile}
        className="absolute right-1 top-1.5 flex h-11 w-11 items-center justify-center text-ink-muted hover:text-gold md:hidden"
        aria-label="Închide meniul"
      >
        <CloseIcon className="h-4 w-4" />
      </button>
    </aside>
  )
}
