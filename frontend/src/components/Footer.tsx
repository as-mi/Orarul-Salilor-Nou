import { useEffect, useState, type CSSProperties } from 'react'

type Articol = { titlu: string; url: string }

/* trei rânduri de valuri pixel: mărimea pixelului, poziția și viteza diferă */
const VALURI: { clasa: string; stil: CSSProperties }[] = [
  { clasa: 'bg-accent/35', stil: { '--wave-px': '8px', top: 0, animationDuration: '6s' } as CSSProperties },
  { clasa: 'bg-ink/60', stil: { '--wave-px': '4px', top: 18, animationDuration: '2.4s' } as CSSProperties },
  { clasa: 'bg-accent', stil: { '--wave-px': '6px', top: 8, animationDuration: '4s' } as CSSProperties },
]

const TITLU = 'hud mb-3 text-accent'
const LINK = 'text-ink-muted hover:text-gold'

export function Footer() {
  const [articole, setArticole] = useState<Articol[]>([])
  const [incarcate, setIncarcate] = useState(false)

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
      {/* valuri pixel animate, intercalate */}
      <div className="relative h-12 overflow-hidden" aria-hidden="true">
        {VALURI.map((v) => (
          <div key={v.clasa} className={`pixel-wave ${v.clasa}`} style={v.stil} />
        ))}
      </div>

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
              <li><a href="#" className={LINK}>Confidențialitate</a></li>
              <li><a href="#" className={LINK}>Cookies</a></li>
              <li><a href="#" className={LINK}>Date personale</a></li>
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
      </div>
    </footer>
  )
}
