import type { CSSProperties } from 'react'
import { useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { Mesaj, Pagina, SeIncarca } from '../components/ui'
import type { GrupaOptiune, Optiuni } from './api'

/* Toate grupele, pe niveluri: un rând pe specializare, o coloană pe an de studiu. */

// ordinea rândurilor; specializările necunoscute vin la sfârșit, alfabetic
const ORDINE = ['MATE', 'MATE-APL', 'MATE-INFO', 'INFO', 'CTI', 'INFO-EN']
const NIVELURI = [
  { id: 'licenta', titlu: 'Licență' },
  { id: 'master', titlu: 'Master' },
] as const

const loc = (d: string) => ORDINE.indexOf(d) + 1 || ORDINE.length + 1
// „Grupa 144” → „144”, „Master 410 (SAL)” → „410 (SAL)”
const scurt = (nume: string) => nume.replace(/^\S+\s+/, '')

export function GrupeView() {
  const { data, eroare } = useApi<Optiuni>('/api/orar/optiuni')
  return (
    <Pagina
      lat
      eticheta={<a href={linkRuta('acasa')} className="hover:text-ink">← Prima pagină</a>}
      titlu="Grupe"
      descriere={data?.perioada && `Alege grupa ca să-i vezi orarul. ${data.perioada.an}, semestrul ${data.perioada.semestru}.`}
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : data.grupe.length === 0 ? (
        <p className="text-sm text-ink-muted">Niciun orar publicat încă.</p>
      ) : (
        NIVELURI.map((n) => {
          const grupe = data.grupe.filter((g) => g.nivel === n.id)
          return grupe.length > 0 && <Tabel key={n.id} titlu={n.titlu} grupe={grupe} domenii={data.domenii} />
        })
      )}
    </Pagina>
  )
}

function Tabel({ titlu, grupe, domenii }: { titlu: string; grupe: GrupaOptiune[]; domenii: Record<string, string> }) {
  const ani = Math.max(...grupe.map((g) => g.an ?? 1))
  const specializari = Array.from(new Set(grupe.map((g) => g.domeniu ?? '-'))).sort(
    (a, b) => loc(a) - loc(b) || a.localeCompare(b),
  )
  const coloane = `minmax(9rem, 12rem) repeat(${ani}, minmax(0, 1fr))`

  return (
    <section className="pixel-frame bg-surface" aria-label={titlu}>
      <h2 className="hud border-b-[3px] border-line py-3 text-center text-gold">{titlu}</h2>
      {specializari.map((s, i) => (
        // pe telefon celulele se așază una sub alta, iar anii fără grupe dispar
        <div
          key={s}
          className={`grid grid-cols-1 md:[grid-template-columns:var(--col)] ${i > 0 ? 'border-t-[3px] border-line' : ''}`}
          style={{ '--col': coloane } as CSSProperties}
        >
          <div className="flex items-center justify-center bg-surface-2 px-3 py-3 text-center text-base leading-tight text-ink md:px-4">
            {domenii[s] ?? s}
          </div>
          {Array.from({ length: ani }, (_, k) => {
            const lista = grupe
              .filter((g) => (g.domeniu ?? '-') === s && (g.an ?? 1) === k + 1)
              .sort((a, b) => a.nume.localeCompare(b.nume, 'ro', { numeric: true }))
            return (
              <div key={k} className={`border-line px-3 py-3 md:border-l-[3px] ${lista.length ? '' : 'max-md:hidden'}`}>
                {lista.length > 0 && (
                  <>
                    <div className="mb-2 text-center text-xs text-ink-muted">ANUL {k + 1}</div>
                    <ul className="flex flex-wrap justify-center gap-2">
                      {lista.map((g) => (
                        <li key={g.slug}>
                          <a
                            href={linkRuta('grupa', g.slug)}
                            title={g.nume}
                            className="pixel-frame-flat inline-flex min-h-10 items-center bg-canvas px-2.5 text-base text-ink hover:bg-surface-2 hover:text-gold hover:[--px-c:var(--color-accent)]"
                          >
                            {scurt(g.nume)}
                          </a>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </div>
            )
          })}
        </div>
      ))}
    </section>
  )
}
