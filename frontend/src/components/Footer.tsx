import { useEffect, useState } from 'react'
import { useInterfata } from '../lib/interfata'
import { ScenaFooter } from './tema/Tema'
import { linkRuta } from '../lib/ruta'

type Articol = { titlu: string; url: string }

const TITLU = 'hud mb-3 text-accent'
const LINK = 'text-ink-muted hover:text-gold'

export function Footer() {
  const [articole, setArticole] = useState<Articol[]>([])
  const [incarcate, setIncarcate] = useState(false)
  const { footer } = useInterfata()

  useEffect(() => {
    fetch('/api/articles', { credentials: 'same-origin' })
      .then((r) => (r.ok ? r.json() : { articole: [] }))
      .then((d) => {
        setArticole(d.articole ?? [])
        setIncarcate(true)
      })
      .catch(() => setIncarcate(true))
  }, [])

  return (
    <footer>
      {/* valurile pixel sau tema perioadei („Customizează interfața”) */}
      <ScenaFooter tema={footer} />

      <div className="border-t-[3px] border-line bg-canvas pb-5 pt-6">
        <div className="mx-auto grid max-w-5xl grid-cols-1 gap-x-6 min-[420px]:grid-cols-2 gap-y-8 px-5 md:px-8 lg:grid-cols-4">
          {/* Aplicația */}
          <div>
            <h2 className={TITLU}>Aplicația</h2>
            <p className="text-xs leading-relaxed text-ink-muted">
              Orarul Facultății de Matematică și Informatică, făcut pentru ASMI.
            </p>
            <a href="https://fmi.unibuc.ro/orar/" target="_blank" rel="noreferrer" className={`mt-2 inline-block text-xs ${LINK}`}>
              Sursa orarelor →
            </a>
          </div>

          {/* ASMI */}
          <div>
            <h2 className={TITLU}>ASMI</h2>
            <ul className="space-y-2 text-xs">
              <li><a href="https://asmi.ro" target="_blank" rel="noreferrer" className={LINK}>Site ASMI</a></li>
              <li><a href="https://instagram.com/asmi.ub" target="_blank" rel="noreferrer" className={LINK}>Instagram</a></li>
              <li><a href="https://www.linkedin.com/company/asmi-ub/" target="_blank" rel="noreferrer" className={LINK}>LinkedIn</a></li>
            </ul>
          </div>

          {/* Politici */}
          <div>
            <h2 className={TITLU}>Politici</h2>
            <ul className="space-y-2 text-xs">
              <li><a href={linkRuta('confidentialitate')} className={LINK}>Confidențialitate</a></li>
              <li><a href={linkRuta('cookies')} className={LINK}>Cookies</a></li>
              <li><a href={linkRuta('date-personale')} className={LINK}>Date personale</a></li>
            </ul>
          </div>

          {/* Articole */}
          <div>
            <h2 className={TITLU}>Ultimele articole ASMI</h2>
            {!incarcate ? (
              <span role="status" className="font-mono text-sm text-ink-muted">
                se încarcă<span className="cursor-blink text-gold">_</span>
              </span>
            ) : articole.length === 0 ? (
              <span className="text-xs text-ink-muted">nimic de afișat</span>
            ) : (
              <ul className="space-y-2.5">
                {articole.map((a, i) => (
                  <li key={a.url} className="flex gap-2">
                    <span className="shrink-0 font-mono text-sm leading-snug text-gold">{String(i + 1).padStart(2, '0')}</span>
                    <a href={a.url} target="_blank" rel="noreferrer" className={`text-xs leading-snug ${LINK}`}>
                      {a.titlu}
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
        <p className="mx-auto mt-8 max-w-5xl px-5 text-xs leading-relaxed text-ink-muted md:px-8">
          Orarul de aici este citit automat din documentele facultății și <strong className="text-ink">poate cuprinde greșeli</strong>;
          sălile marcate libere pot avea, în paralel, evenimente care nu apar în orar. Mai multe, în{' '}
          <a href={linkRuta('confidentialitate')} className={LINK}>politica de confidențialitate</a>.
        </p>
      </div>
    </footer>
  )
}
