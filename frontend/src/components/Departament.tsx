import { useEffect, useRef, useState } from 'react'
import { useDepartamente, type Departament } from '../lib/departamente'
import { ChevronIcon } from './icons'

/* Departamentul unui voluntar: o insignă cu pătratul culorii lui (fără benzi colorate pe margini)
   și alegerea lui dintr-un meniu compact. */

export function InsignaDepartament({ d, mic = false }: { d: Departament; mic?: boolean }) {
  return (
    <span
      className={`pixel-frame-flat inline-flex max-w-full items-center gap-1.5 bg-canvas ${mic ? 'px-1.5 text-xs leading-5' : 'px-2 text-sm leading-6'} text-ink`}
      title={d.activ ? d.nume : `${d.nume} (oprit)`}
    >
      <span aria-hidden="true" className={`${mic ? 'h-2 w-2' : 'h-2.5 w-2.5'} shrink-0`} style={{ background: d.culoare }} />
      <span className="truncate">{d.nume}</span>
    </span>
  )
}

/* Butonul arată departamentul ales (sau „alege departamentul”); meniul are departamentele active
   și „niciunul”. Meniul se deschide sub buton, cât să încapă și pe telefon. */
export function AlegeDepartament({ departamente, ales, onAlege, lucreaza = false, eticheta = 'Departamentul' }: {
  departamente: Departament[]
  ales: number | null
  onAlege: (id: number | null) => void
  lucreaza?: boolean
  eticheta?: string
}) {
  const [deschis, setDeschis] = useState(false)
  const cutie = useRef<HTMLDivElement>(null)
  const curent = departamente.find((d) => d.id === ales) ?? null

  useEffect(() => {
    if (!deschis) return
    const afara = (e: MouseEvent) => cutie.current && !cutie.current.contains(e.target as Node) && setDeschis(false)
    const tasta = (e: KeyboardEvent) => e.key === 'Escape' && setDeschis(false)
    document.addEventListener('mousedown', afara)
    document.addEventListener('keydown', tasta)
    return () => {
      document.removeEventListener('mousedown', afara)
      document.removeEventListener('keydown', tasta)
    }
  }, [deschis])

  const optiune = 'flex min-h-11 w-full items-center gap-3 px-3 py-2 text-left text-sm hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none'
  return (
    <div ref={cutie} className="relative inline-block max-w-full">
      <button
        type="button"
        disabled={lucreaza}
        onClick={() => setDeschis((x) => !x)}
        aria-haspopup="listbox"
        aria-expanded={deschis}
        aria-label={`${eticheta}: ${curent?.nume ?? 'niciunul'}`}
        className={`pixel-frame-flat inline-flex min-h-11 max-w-full items-center gap-2 px-3 text-sm disabled:opacity-60 ${
          curent ? 'bg-surface-2 text-ink' : 'bg-surface-2 text-gold'
        }`}
      >
        {curent ? (
          <span aria-hidden="true" className="h-2.5 w-2.5 shrink-0" style={{ background: curent.culoare }} />
        ) : (
          <span aria-hidden="true" className="h-2.5 w-2.5 shrink-0 border-2 border-gold" />
        )}
        <span className="truncate">{curent ? curent.nume : 'alege departamentul'}</span>
        <ChevronIcon className={`h-3 w-3 shrink-0 ${deschis ? '-rotate-90' : 'rotate-90'}`} />
      </button>
      {deschis && (
        <ul role="listbox" aria-label={eticheta} className="pixel-frame absolute left-0 top-full z-30 mt-2 w-[min(18rem,calc(100vw-2rem))] bg-surface p-1">
          {departamente
            .filter((d) => d.activ || d.id === ales)
            .map((d) => (
              <li key={d.id} role="option" aria-selected={d.id === ales}>
                <button
                  type="button"
                  className={optiune}
                  onClick={() => {
                    setDeschis(false)
                    if (d.id !== ales) onAlege(d.id)
                  }}
                >
                  <span aria-hidden="true" className="h-3 w-3 shrink-0" style={{ background: d.culoare }} />
                  <span className="min-w-0 flex-1 truncate text-ink">{d.nume}</span>
                  {d.id === ales && <span className="text-accent">✓</span>}
                </button>
              </li>
            ))}
          <li role="option" aria-selected={ales === null} className="mt-1 border-t-2 border-line pt-1">
            <button
              type="button"
              className={`${optiune} text-ink-muted`}
              onClick={() => {
                setDeschis(false)
                if (ales !== null) onAlege(null)
              }}
            >
              <span aria-hidden="true" className="h-3 w-3 shrink-0 border-2 border-line" />
              niciunul
            </button>
          </li>
        </ul>
      )}
    </div>
  )
}

/* Departamentele unui eveniment (publicurile `dep`), ca insigne; `puncte`: doar pătratele culorilor
   (în grila lunii, unde nu e loc de nume). */
export function DepartamenteEveniment({ publicuri, puncte = false }: { publicuri: { tip: string; valoare: string }[]; puncte?: boolean }) {
  const toate = useDepartamente()
  const ale = publicuri
    .filter((p) => p.tip === 'dep')
    .map((p) => toate?.find((d) => d.cheie === p.valoare))
    .filter((d): d is Departament => !!d)
  if (ale.length === 0) return null
  if (puncte)
    return (
      <span className="flex shrink-0 gap-0.5" title={ale.map((d) => d.nume).join(', ')}>
        {ale.map((d) => (
          <span key={d.id} aria-hidden="true" className="h-2 w-2" style={{ background: d.culoare }} />
        ))}
        <span className="sr-only">{ale.map((d) => d.nume).join(', ')}</span>
      </span>
    )
  return (
    <span className="flex flex-wrap gap-1.5">
      {ale.map((d) => (
        <InsignaDepartament key={d.id} d={d} mic />
      ))}
    </span>
  )
}
