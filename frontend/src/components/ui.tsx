import { cloneElement, isValidElement, useId, type ButtonHTMLAttributes, type ReactElement, type ReactNode } from 'react'
import { AlertIcon, CheckIcon } from './icons'

/* Piese comune ale paginilor (admin și publice), în tema pixel. */

export function Pagina({
  eticheta,
  titlu,
  descriere,
  lat,
  children,
}: {
  /* textul mic, auriu, de deasupra titlului: doar când spune altceva decât titlul (un link înapoi) */
  eticheta?: ReactNode
  titlu: ReactNode
  descriere?: ReactNode
  lat?: boolean
  children: ReactNode
}) {
  return (
    <div className={`mx-auto px-4 py-8 md:px-8 md:py-12 ${lat ? 'max-w-7xl' : 'max-w-5xl'}`}>
      {eticheta && <div className="hud mb-2 text-gold">{eticheta}</div>}
      <h1 className="pixel-title text-3xl leading-tight text-ink md:text-4xl">{titlu}</h1>
      {descriere && <p className="mt-3 max-w-3xl text-sm text-ink-muted">{descriere}</p>}
      <div className="mt-8 space-y-8">{children}</div>
    </div>
  )
}

export function AdminPage(props: Omit<Parameters<typeof Pagina>[0], 'eticheta'>) {
  return <Pagina {...props} />
}

export function Sectiune({
  titlu,
  actiuni,
  children,
}: {
  titlu: string
  actiuni?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="pixel-frame bg-surface p-4 md:p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="hud text-accent">{titlu}</h2>
        {actiuni}
      </div>
      {children}
    </section>
  )
}

type Varianta = 'primar' | 'secundar' | 'pericol'

const VARIANTE: Record<Varianta, string> = {
  primar: 'bg-accent text-void [--px-c:var(--color-accent-strong)] hover:bg-gold hover:[--px-c:var(--color-ink)]',
  secundar: 'bg-surface-2 text-ink hover:text-gold hover:[--px-c:var(--color-gold)]',
  pericol: 'bg-surface-2 text-coral [--px-c:var(--color-coral)] hover:bg-coral hover:text-void',
}

export function Buton({
  varianta = 'secundar',
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { varianta?: Varianta }) {
  return (
    <button
      type="button"
      {...props}
      className={`pixel-frame pixel-press inline-flex min-h-11 items-center justify-center gap-2 px-4 py-2 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTE[varianta]} ${className}`}
    />
  )
}

type Ton = 'eroare' | 'avertisment' | 'ok' | 'info'

const TONURI: Record<Ton, string> = {
  eroare: 'text-coral [--px-c:var(--color-coral)]',
  avertisment: 'text-gold [--px-c:var(--color-gold)]',
  ok: 'text-grass [--px-c:var(--color-grass)]',
  info: 'text-accent [--px-c:var(--color-accent)]',
}

export function Mesaj({ ton, children }: { ton: Ton; children: ReactNode }) {
  return (
    <div
      role={ton === 'eroare' ? 'alert' : 'status'}
      className={`pixel-frame-flat flex items-start gap-3 bg-canvas px-4 py-3 text-sm ${TONURI[ton]}`}
    >
      {ton === 'ok' ? (
        <CheckIcon className="mt-0.5 h-4 w-4 shrink-0" />
      ) : (
        <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" />
      )}
      <div className="min-w-0 text-ink">{children}</div>
    </div>
  )
}

export function Cifra({ eticheta, valoare, ton }: { eticheta: string; valoare: ReactNode; ton?: Ton }) {
  return (
    <div className="bg-surface-2 px-3 py-3">
      <div className={`font-mono text-3xl leading-none ${ton ? TONURI[ton] : 'text-ink'}`}>{valoare}</div>
      <div className="mt-1 text-xs text-ink-muted">{eticheta}</div>
    </div>
  )
}

/* Eroarea unui câmp: coral, îngroșată, cu pictogramă, anunțată cititoarelor de ecran. */
export function EroareCamp({ id, children }: { id?: string; children: ReactNode }) {
  return (
    <span id={id} role="alert" className="mt-1.5 flex items-start gap-1.5 text-sm font-semibold text-coral">
      <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" />
      <span className="min-w-0">{children}</span>
    </span>
  )
}

/* Un câmp cu eticheta lui; cu `eroare`, câmpul primește aria-invalid (chenar coral, vezi INPUT) și
   aria-describedby către eroarea afișată sub el. */
export function Camp({ eticheta, ajutor, eroare, children }: { eticheta: string; ajutor?: string; eroare?: string | null; children: ReactNode }) {
  const id = useId()
  const camp =
    eroare && isValidElement(children)
      ? cloneElement(children as ReactElement<Record<string, unknown>>, { 'aria-invalid': true, 'aria-describedby': `${id}-eroare` })
      : children
  const etichetat = (
    <label className="block min-w-0">
      <span className="mb-1.5 block text-xs font-semibold text-ink">{eticheta}</span>
      {camp}
      {ajutor && <span className="mt-1 block text-xs text-ink-muted">{ajutor}</span>}
    </label>
  )
  // fără prop-ul `eroare`, marcajul de dinainte; cu el (și null), învelișul rămâne stabil, ca
  // focusul să nu se piardă când eroarea apare sau dispare
  if (eroare === undefined) return etichetat
  return (
    <div className="min-w-0">
      {etichetat}
      {eroare && <EroareCamp id={`${id}-eroare`}>{eroare}</EroareCamp>}
    </div>
  )
}

export const INPUT =
  'pixel-frame-flat block min-h-11 w-full bg-canvas px-3 py-2 font-mono text-base text-ink placeholder:text-ink-muted/70 focus:[--px-c:var(--color-gold)] focus:outline-none aria-[invalid=true]:[--px-c:var(--color-coral)] aria-[invalid=true]:focus:[--px-c:var(--color-coral)]'

export function SeIncarca() {
  return (
    <p role="status" className="font-mono text-base text-ink-muted">
      se încarcă<span className="cursor-blink text-gold">_</span>
    </p>
  )
}

export function Insigna({ children, ton = 'info' }: { children: ReactNode; ton?: Ton }) {
  return (
    <span className={`pixel-frame-flat inline-block bg-canvas px-1.5 font-mono text-sm leading-5 ${TONURI[ton]}`}>
      {children}
    </span>
  )
}
