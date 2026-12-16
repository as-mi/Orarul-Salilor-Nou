import { AccountIcon, CalendarIcon, CapIcon, LockIcon, RoomIcon } from './icons'
import { Cautare, type Tab } from '../orar/Cautare'
import { linkRuta } from '../lib/ruta'
import asmiLogo from '../assets/asmi.png'

const MODULE = [
  { icon: <CalendarIcon className="h-8 w-8" />, nume: 'calendar', titlu: 'Calendar ASMI', desc: 'Evenimente și termene', href: linkRuta('calendar') },
  { icon: <RoomIcon className="h-8 w-8" />, nume: 'sali', titlu: 'Săli', desc: 'Gradul de ocupare al fiecărei săli', href: linkRuta('sali') },
  { icon: <AccountIcon className="h-8 w-8" />, nume: 'profesori', titlu: 'Profesori', desc: 'Orarul fiecărui profesor', href: linkRuta('profesori') },
  { icon: <CapIcon className="h-8 w-8" />, nume: 'tutoriate', titlu: 'Tutoriate', desc: 'Tutoriatele semestrului', href: linkRuta('tutoriate') },
]

export function Landing({ tab }: { tab?: Tab }) {
  return (
    <div className="mx-auto max-w-5xl px-5 py-10 md:px-8 md:py-14">
      <h1 className="pixel-title flex items-center gap-4 text-4xl leading-tight text-ink md:text-5xl">
        <img src={asmiLogo} alt="ASMI" className="h-12 w-12 shrink-0 md:h-14 md:w-14" />
        <span>
          Orarul <span className="text-accent">Sălilor</span>
        </span>
      </h1>
      <div className="pixel-rule mt-6" aria-hidden="true" />

      <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {/* în locul cardului Grupe: căutarea în orar */}
        <div className="sm:col-span-2">
          <Cautare tabInitial={tab} />
        </div>
        {MODULE.map((m) => {
          const Tag = m.href ? 'a' : 'div'
          return (
          <Tag
            key={m.nume}
            href={m.href ?? undefined}
            className="pixel-frame block bg-surface p-5 hover:-translate-y-[3px] hover:[--px-c:var(--color-accent)]"
          >
            <div className="mb-4 flex items-start justify-between">
              <span aria-hidden="true" className="flex h-12 w-12 items-center justify-center bg-surface-2 text-accent">{m.icon}</span>
              <span className="font-mono text-base leading-none text-ink-muted">/{m.nume}</span>
            </div>
            <h2 className="text-lg font-semibold leading-tight text-ink">{m.titlu}</h2>
            <div className="mt-1 text-sm text-ink-muted">{m.desc}</div>
            {m.href ? (
              <div className="hud mt-4 text-accent">deschide →</div>
            ) : (
              <div className="hud mt-4 flex items-center gap-2 text-gold">
                <LockIcon className="h-4 w-4" />
                în curând
              </div>
            )}
          </Tag>
          )
        })}
      </div>
    </div>
  )
}
