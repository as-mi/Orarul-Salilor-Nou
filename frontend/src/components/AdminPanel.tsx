import { useEffect, useState, type ReactNode } from 'react'
import { poate, type UserInfo } from '../lib/api'
import { AlertIcon, CalendarIcon, CapIcon, CheckIcon, ChevronIcon, CloseIcon, DatabaseIcon, GridIcon, LockIcon, PeopleIcon, RoomIcon, SettingsIcon, UploadIcon, WandIcon } from './icons'

export type AdminView = 'overview' | 'incarcare' | 'citire' | 'structura' | 'generator' | 'sali' | 'calendar' | 'schema' | 'users' | 'voluntari' | 'sesizari' | 'interfata'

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
  { id: 'voluntari', label: 'Voluntari', scurt: 'Voluntari', icon: <CapIcon className="h-4 w-4" />, acces: (u) => poate(u, 'voluntari') },
  { id: 'users', label: 'Utilizatori', scurt: 'Utilizatori', icon: <PeopleIcon className="h-4 w-4" />, acces: (u) => poate(u, 'utilizatori') },
  { id: 'interfata', label: 'Customizează interfața', scurt: 'Interfață', icon: <SettingsIcon className="h-4 w-4" />, acces: (u) => poate(u, 'interfata') },
  { id: 'incarcare', label: 'Încărcare orar', scurt: 'Încărcare', icon: <UploadIcon className="h-4 w-4" />, acces: (u) => poate(u, 'incarcare') },
  { id: 'generator', label: 'Generator de orare', scurt: 'Generator', icon: <WandIcon className="h-4 w-4" />, acces: (u) => u.e_admin, blocat: 'în curând' },
  { id: 'schema', label: 'Schema bazei de date', scurt: 'Schema', icon: <DatabaseIcon className="h-4 w-4" />, acces: (u) => u.e_admin },
]

/* Adresa fiecărei secțiuni: /panou-admin (Overview) și /panou-admin/<segment>. */
const SEGMENTE: Record<AdminView, string> = {
  overview: '',
  citire: 'citire-orar',
  sesizari: 'sesizari',
  sali: 'sali',
  structura: 'structura-anului',
  calendar: 'calendar',
  users: 'utilizatori',
  voluntari: 'voluntari',
  interfata: 'interfata',
  incarcare: 'incarcare-orar',
  generator: 'generator',
  schema: 'schema',
}

export const linkAdmin = (v: AdminView) => (SEGMENTE[v] ? `/panou-admin/${SEGMENTE[v]}` : '/panou-admin')

/* Secțiunea dintr-o adresă; null = segment necunoscut. Fără segment: Overview. */
export function sectiuneDin(segment: string | null): AdminView | null {
  if (!segment) return 'overview'
  const gasit = (Object.entries(SEGMENTE) as [AdminView, string][]).find(([, s]) => s === segment)
  return gasit ? gasit[0] : null
}

/* Secțiunile pe care le vede un cont (și cele blocate, afișate cu lacăt). */
export const navPentru = (u: UserInfo | null) => (u ? ADMIN_NAV.filter((n) => n.acces(u)) : [])

/* Secțiunile care se pot deschide. */
export const deschise = (nav: NavItem[]) => nav.filter((n) => !n.blocat)

type Props = {
  nav: NavItem[]
  view: AdminView
  onClose: () => void
}

/* O intrare din meniu: link spre secțiune (se poate deschide și în altă filă) sau, blocată, un buton dezactivat. */
function Intrare({ item, activ, className, onClick, children }: {
  item: NavItem
  activ: boolean
  className: string
  onClick?: () => void
  children: ReactNode
}) {
  if (item.blocat) {
    return (
      <button type="button" disabled title={`${item.label}: ${item.blocat}`} className={className}>
        {children}
      </button>
    )
  }
  return (
    <a href={linkAdmin(item.id)} aria-current={activ ? 'page' : undefined} onClick={onClick} className={className}>
      {children}
    </a>
  )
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
export function AdminPanel({ nav, view, onClose }: Props) {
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
          <Intrare
            key={item.id}
            item={item}
            activ={view === item.id}
            className={`flex min-h-11 w-full items-center gap-3 px-3 py-2 text-left text-sm font-medium ${
              view === item.id ? ACTIV : INACTIV
            }`}
          >
            <span className="flex h-4 w-4 shrink-0 items-center justify-center">{item.icon}</span>
            {item.label}
            {item.blocat && <Lacat text={item.blocat} />}
          </Intrare>
        ))}
      </nav>
    </aside>
  )
}

/* Telefon: sub bara de sus, secțiunea curentă; un tap deschide lista tuturor secțiunilor
   (o bandă derulabilă ascundea majoritatea lor). */
export function AdminTabs({ nav, view, onClose }: Props) {
  const [deschis, setDeschis] = useState(false)
  const curenta = nav.find((n) => n.id === view)
  useEffect(() => {
    if (!deschis) return
    const tasta = (e: KeyboardEvent) => e.key === 'Escape' && setDeschis(false)
    document.addEventListener('keydown', tasta)
    return () => document.removeEventListener('keydown', tasta)
  }, [deschis])

  return (
    <div className="relative shrink-0 border-b-[3px] border-line bg-surface md:hidden">
      <div className="flex items-stretch">
        <button
          type="button"
          onClick={() => setDeschis((d) => !d)}
          aria-expanded={deschis}
          aria-controls="sectiuni-admin"
          className="flex min-h-12 min-w-0 flex-1 items-center gap-3 px-4 text-left"
        >
          <span className="hud shrink-0 text-[0.65rem] text-gold">Admin</span>
          <span className="flex min-w-0 items-center gap-2 text-sm font-semibold text-ink">
            <span className="flex h-4 w-4 shrink-0 items-center justify-center text-accent">{curenta?.icon}</span>
            <span className="truncate">{curenta?.label ?? 'Alege o secțiune'}</span>
          </span>
          <span className="ml-auto flex shrink-0 items-center gap-1.5 text-xs text-ink-muted">
            {deschis ? 'Închide' : 'Secțiuni'}
            <ChevronIcon className={`h-3 w-3 ${deschis ? '-rotate-90' : 'rotate-90'}`} />
          </span>
        </button>
        <button
          type="button"
          onClick={onClose}
          className="flex w-12 shrink-0 items-center justify-center border-l-[3px] border-line text-ink-muted hover:text-gold"
          aria-label="Închide panoul admin"
        >
          <CloseIcon className="h-4 w-4" />
        </button>
      </div>
      {deschis && (
        <>
          <div className="fixed inset-0 z-30 bg-void/70" aria-hidden="true" onClick={() => setDeschis(false)} />
          <nav
            id="sectiuni-admin"
            aria-label="Navigare panou admin"
            className="absolute inset-x-0 top-full z-40 grid max-h-[70dvh] grid-cols-2 gap-2 overflow-y-auto border-b-[3px] border-line bg-surface p-3"
          >
            {nav.map((item) => (
              <Intrare
                key={item.id}
                item={item}
                activ={view === item.id}
                onClick={() => setDeschis(false)}
                className={`relative flex min-h-12 items-center gap-2 px-3 text-left text-sm font-medium ${view === item.id ? ACTIV : `bg-surface-2 ${INACTIV}`}`}
              >
                <span className="flex h-4 w-4 shrink-0 items-center justify-center">{item.icon}</span>
                <span className="min-w-0">
                  <span className="block leading-tight">{item.label}</span>
                  {item.blocat && <span className="block text-xs text-ink-muted">{item.blocat}</span>}
                </span>
              </Intrare>
            ))}
          </nav>
        </>
      )}
    </div>
  )
}
