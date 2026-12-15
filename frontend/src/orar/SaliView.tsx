import { useState } from 'react'
import { useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { INPUT, Insigna, Mesaj, Pagina, SeIncarca } from '../components/ui'
import type { Ocupare } from './api'

/* Toate sălile fizice, cu gradul de ocupare săptămânal. */
export function SaliView() {
  const { data, eroare } = useApi<Ocupare>('/api/orar/sali')
  const [filtru, setFiltru] = useState('')
  const lista = data?.sali.filter((s) => s.nume.toLowerCase().includes(filtru.trim().toLowerCase())) ?? []

  return (
    <Pagina
      eticheta={<a href={linkRuta('acasa', null, { tab: 'sali' })} className="hover:text-ink">← Săli</a>}
      titlu="Gradul de ocupare"
      descriere={
        data &&
        `Orele pe săptămână din ${data.ore_disponibile} (luni–vineri, 8–20); activitățile din două în două săptămâni contează pe jumătate. ${data.perioada.an}, semestrul ${data.perioada.semestru}.`
      }
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : (
        <>
          <label className="block max-w-sm">
            <span className="sr-only">Caută o sală</span>
            <input className={INPUT} placeholder="caută o sală…" value={filtru} onChange={(e) => setFiltru(e.target.value)} />
          </label>
          <ul className="space-y-2">
            {lista.map((s) => {
              const p = Math.round(s.ocupare * 100)
              const c = p >= 85 ? 'var(--color-coral)' : p >= 60 ? 'var(--color-gold)' : 'var(--color-grass)'
              return (
                <li key={s.slug}>
                  <a href={linkRuta('sala', s.slug)} className="group flex flex-wrap items-center gap-x-4 gap-y-1 bg-surface px-3 py-2 hover:bg-surface-2">
                    <span className="w-36 text-base text-ink group-hover:text-gold">{s.nume}</span>
                    <span
                      className="h-4 min-w-40 flex-1 bg-canvas"
                      role="meter"
                      aria-label={`ocupare ${s.nume}`}
                      aria-valuenow={p}
                      aria-valuemin={0}
                      aria-valuemax={100}
                    >
                      <span className="block h-full" style={{ width: `${p}%`, background: c }} />
                    </span>
                    <span className="w-28 text-right font-mono text-base text-ink">
                      {p}% · {s.ore}h
                    </span>
                    {s.blocata && <Insigna ton="avertisment">blocată</Insigna>}
                  </a>
                </li>
              )
            })}
          </ul>
          {lista.length === 0 && <p className="text-sm text-ink-muted">Nicio sală găsită.</p>}
        </>
      )}
    </Pagina>
  )
}
