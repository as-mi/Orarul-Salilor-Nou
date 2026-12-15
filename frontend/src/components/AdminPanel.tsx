import type { ReactNode } from 'react'
import { poate, type UserInfo } from '../lib/api'
import { AlertIcon, CalendarIcon, CheckIcon, CloseIcon, DatabaseIcon, GridIcon, LockIcon, PeopleIcon, RoomIcon, SettingsIcon, UploadIcon, WandIcon } from './icons'

export type AdminView = 'overview' | 'incarcare' | 'citire' | 'structura' | 'generator' | 'sali' | 'calendar' | 'schema' | 'users' | 'sesizari' | 'interfata'

type NavItem = {
  id: AdminView
  label: string
  scurt: string
  icon: ReactNode
  acces: (u: UserInfo) => boolean
  /* blocată: apare în meniu cu lacăt, dar nu se poate deschide (de ex. „în curând”) */
  blocat?: string
}

/* Fiecare acțiune de admin are secțiunea ei; ordinea e cea din meniu. `acces` oglindește gărzile
   din backend (app/admin/__init__.py): o secțiune fără drept nici nu apare. */
export const ADMIN_NAV: NavItem[] = [
  { id: 'overview', label: 'Overview', scurt: 'Overview', icon: <GridIcon className="h-4 w-4" />, acces: (u) => u.are_panou },
  { id: 'citire', label: 'Citire de pe site', scurt: 'Citire', icon: <CheckIcon className="h-4 w-4" />, acces: (u) => poate(u, 'incarcare') || poate(u, 'review') },
  { id: 'sesizari', label: 'Sesizări', scurt: 'Sesizări', icon: <AlertIcon className="h-4 w-4" />, acces: (u) => poate(u, 'sesizari') },
  { id: 'sali', label: 'Săli și rezervări', scurt: 'Săli', icon: <RoomIcon className="h-4 w-4" />, acces: (u) => poate(u, 'evenimente') },
  { id: 'structura', label: 'Structura anului', scurt: 'Structura', icon: <CalendarIcon className="h-4 w-4" />, acces: (u) => poate(u, 'structura') },
  { id: 'calendar', label: 'Calendar ASMI', scurt: 'Calendar', icon: <CalendarIcon className="h-4 w-4" />, acces: (u) => poate(u, 'evenimente') },
  { id: 'users', label: 'Utilizatori', scurt: 'Utilizatori', icon: <PeopleIcon className="h-4 w-4" />, acces: (u) => poate(u, 'utilizatori') },
  { id: 'interfata', label: 'Customizează interfața', scurt: 'Interfață', icon: <SettingsIcon className="h-4 w-4" />, acces: (u) => poate(u, 'interfata') },
  { id: 'incarcare', label: 'Încărcare orar', scurt: 'Încărcare', icon: <UploadIcon className="h-4 w-4" />, acces: (u) => poate(u, 'incarcare') },
  { id: 'generator', label: 'Generator de orare', scurt: 'Generator', icon: <WandIcon className="h-4 w-4" />, acces: (u) => u.e_admin, blocat: 'în curând' },
  { id: 'schema', label: 'Schema bazei de date', scurt: 'Schema', icon: <DatabaseIcon className="h-4 w-4" />, acces: (u) => u.e_admin },
]

/* Secțiunile pe care le vede un cont (și cele blocate, afișate cu lacăt). */
export const navPentru = (u: UserInfo | null) => (u ? ADMIN_NAV.filter((n) => n.acces(u)) : [])

/* Secțiunile care se pot deschide. */
export const deschise = (nav: NavItem[]) => nav.filter((n) => !n.blocat)

type Props = {
  nav: NavItem[]
  view: AdminView
  onSelectView: (v: AdminView) => void
  onClose: () => void
}

function Lacat({ text }: { text: string }) {
  return (
    <span className="ml-auto flex items-center gap-1 text-xs text-ink-muted">
      <LockIcon className="h-3 w-3" />
      <span className="sr-only">blocată, </span>
      {text}
    </span>
  )
}

const ACTIV = 'pixel-frame-flat bg-accent font-semibold text-void [--px-c:var(--color-accent-strong)]'
const INACTIV = 'text-ink-muted hover:bg-surface-2 hover:text-ink disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:bg-transparent disabled:hover:text-ink-muted'

/* Desktop: coloană lângă sidebar. Pe telefon e înlocuită de <AdminTabs />. */
export function AdminPanel({ nav, view, onSelectView, onClose }: Props) {
  return (
    <aside className="hidden w-[240px] shrink-0 flex-col border-r-[3px] border-line bg-surface md:flex">
      <div className="flex h-14 shrink-0 items-center justify-between border-b-[3px] border-line px-4">
        <div className="hud text-gold">Panou admin</div>
        <button
          type="button"
          onClick={onClose}
          className="-mr-2 flex h-11 w-11 items-center justify-center text-ink-muted hover:text-gold"
          aria-label="Închide panoul"
        >
          <CloseIcon className="h-4 w-4" />
        </button>
      </div>

      <nav className="shrink-0 space-y-2 px-3 py-4" aria-label="Navigare panou admin">
        {nav.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => !item.blocat && onSelectView(item.id)}
            disabled={!!item.blocat}
            title={item.blocat ? `${item.label}: ${item.blocat}` : undefined}
            aria-current={view === item.id ? 'page' : undefined}
            className={`flex min-h-11 w-full items-center gap-3 px-3 py-2 text-left text-sm font-medium ${
              view === item.id ? ACTIV : INACTIV
            }`}
          >
            <span className="flex h-4 w-4 shrink-0 items-center justify-center">{item.icon}</span>
            {item.label}
            {item.blocat && <Lacat text={item.blocat} />}
          </button>
        ))}
      </nav>
    </aside>
  )
}

/* Telefon: bandă de taburi sub bara de sus, derulabilă orizontal. */
export function AdminTabs({ nav, view, onSelectView, onClose }: Props) {
  return (
    <div className="flex shrink-0 items-center border-b-[3px] border-line bg-surface md:hidden">
      <nav className="flex min-w-0 flex-1 gap-2 overflow-x-auto px-3 py-2" aria-label="Navigare panou admin">
        {nav.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => !item.blocat && onSelectView(item.id)}
            disabled={!!item.blocat}
            title={item.blocat ? `${item.label}: ${item.blocat}` : undefined}
            aria-current={view === item.id ? 'page' : undefined}
            className={`flex h-11 shrink-0 items-center gap-2 px-3 text-sm font-medium ${
              view === item.id ? ACTIV : INACTIV
            }`}
          >
            <span className="flex h-4 w-4 shrink-0 items-center justify-center">{item.icon}</span>
            {item.scurt}
            {item.blocat && <Lacat text={item.blocat} />}
          </button>
        ))}
      </nav>
      <button
        type="button"
        onClick={onClose}
        className="flex h-11 w-11 shrink-0 items-center justify-center border-l-[3px] border-line text-ink-muted hover:text-gold"
        aria-label="Închide panoul admin"
      >
        <CloseIcon className="h-4 w-4" />
      </button>
    </div>
  )
}
