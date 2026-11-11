import { AccountIcon, CalendarIcon, CapIcon, PeopleIcon, RoomIcon } from './icons'

const MODULE = [
  { icon: <PeopleIcon className="h-6 w-6" />, nume: 'grupe', titlu: 'Grupe', desc: 'Orarul grupei tale, cu semigrupe și opționale', span: true },
  { icon: <CalendarIcon className="h-6 w-6" />, nume: 'calendar', titlu: 'Calendar ASMI', desc: 'Evenimente și termene', span: false },
  { icon: <RoomIcon className="h-6 w-6" />, nume: 'sali', titlu: 'Săli', desc: 'Când e liberă o sală', span: false },
  { icon: <AccountIcon className="h-6 w-6" />, nume: 'profesori', titlu: 'Profesori', desc: 'Orarul fiecărui profesor', span: false },
  { icon: <CapIcon className="h-6 w-6" />, nume: 'tutoriate', titlu: 'Tutoriate', desc: 'Tutoriatele semestrului', span: false },
]

export function Landing() {
  return (
    <div className="mx-auto max-w-5xl px-5 py-10 md:px-8 md:py-14">
      <h1 className="text-3xl font-bold tracking-tight text-ink md:text-4xl">
        Orarul{' '}
        <span className="bg-gradient-to-r from-accent to-accent-strong bg-clip-text text-transparent">Sălilor</span>
      </h1>

      <div className="mt-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {MODULE.map((m) => (
          <div
            key={m.nume}
            className={`group rounded-xl border border-line bg-surface p-5 transition hover:border-accent/40 ${m.span ? 'sm:col-span-2' : ''}`}
          >
            <div className="mb-4 flex items-center justify-between">
              <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-surface-2 text-accent">{m.icon}</span>
              <span className="font-mono text-[0.72rem] text-ink-muted">/{m.nume}</span>
            </div>
            <div className="text-base font-semibold text-ink">{m.titlu}</div>
            <div className="mt-1 text-sm text-ink-muted">{m.desc}</div>
            <div className="mt-3 font-mono text-[0.72rem] text-ink-muted/70">// în curând</div>
          </div>
        ))}
      </div>
    </div>
  )
}
