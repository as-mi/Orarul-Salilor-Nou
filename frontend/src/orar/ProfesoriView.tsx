import { useMemo, useState } from 'react'
import { useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { INPUT, Mesaj, Pagina, SeIncarca } from '../components/ui'
import type { Optiuni } from './api'

/* Toți profesorii cu ore în semestrul curent, alfabetic (ordine românească: Ș după S, Ț după T),
   grupați pe inițială. Căutarea ignoră diacriticele și majusculele. */

const fara = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const ordine = new Intl.Collator('ro', { sensitivity: 'base', numeric: true })
const idLitera = (l: string) => `profesori-${l}`

export function ProfesoriView() {
  const { data, eroare } = useApi<Optiuni>('/api/orar/optiuni')
  const [filtru, setFiltru] = useState('')

  const grupuri = useMemo(() => {
    const q = fara(filtru.trim())
    const lista = (data?.profesori ?? []).filter((p) => !q || fara(p.nume).includes(q)).sort((a, b) => ordine.compare(a.nume, b.nume))
    const m = new Map<string, typeof lista>()
    for (const p of lista) {
      const l = p.nume.charAt(0).toLocaleUpperCase('ro')
      m.set(l, [...(m.get(l) ?? []), p])
    }
    return [...m.entries()]
  }, [data, filtru])

  const total = grupuri.reduce((n, [, l]) => n + l.length, 0)

  return (
    <Pagina
      lat
      eticheta={<a href={linkRuta('acasa')} className="hover:text-ink">← Prima pagină</a>}
      titlu="Profesori"
      descriere={data?.perioada && `Alege profesorul ca să-i vezi orarul. ${data.perioada.an}, semestrul ${data.perioada.semestru}.`}
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : data.profesori.length === 0 ? (
        <p className="text-sm text-ink-muted">Niciun orar publicat încă.</p>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
            <label className="block w-full max-w-sm">
              <span className="sr-only">Caută un profesor</span>
              <input className={INPUT} placeholder="caută un profesor…" value={filtru} onChange={(e) => setFiltru(e.target.value)} />
            </label>
            <span className="text-sm text-ink-muted" aria-live="polite">
              {total} {total === 1 ? 'profesor' : 'profesori'}
            </span>
          </div>

          {grupuri.length > 1 && (
            <nav aria-label="Salt la literă" className="flex flex-wrap gap-1">
              {grupuri.map(([l]) => (
                <button
                  key={l}
                  type="button"
                  onClick={() => document.getElementById(idLitera(l))?.scrollIntoView({ behavior: 'smooth', block: 'start' })}
                  className="pixel-frame-flat min-h-9 min-w-9 bg-surface px-2 text-base text-ink hover:bg-surface-2 hover:text-gold"
                >
                  {l}
                </button>
              ))}
            </nav>
          )}

          {grupuri.length === 0 ? (
            <p className="text-sm text-ink-muted">Niciun profesor găsit.</p>
          ) : (
            <div className="space-y-6">
              {grupuri.map(([l, lista]) => (
                <section key={l} id={idLitera(l)} aria-label={`Litera ${l}`} className="scroll-mt-4">
                  <h2 className="hud mb-2 border-b-[3px] border-line pb-1 text-gold">{l}</h2>
                  <ul className="grid grid-cols-1 gap-1 sm:grid-cols-2 lg:grid-cols-3">
                    {lista.map((p) => (
                      <li key={p.slug}>
                        <a href={linkRuta('profesor', p.slug)} className="block bg-surface px-3 py-2 text-base text-ink hover:bg-surface-2 hover:text-gold">
                          {p.nume}
                        </a>
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          )}
        </>
      )}
    </Pagina>
  )
}
