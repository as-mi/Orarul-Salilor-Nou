import { useEffect, useId, useState } from 'react'
import type { ProfesorRef } from '../lib/api'
import { api } from '../lib/http'
import { INPUT } from './ui'

/* Caută un profesor din orar (cel puțin 2 litere) și îl alege. Folosit la cererea rolului de
   profesor și în „Utilizatori”, când un admin dă rolul direct. */
export function AlegeProfesor({
  eticheta = 'Profesorul',
  onAlege,
}: {
  eticheta?: string
  onAlege: (p: ProfesorRef) => void
}) {
  const id = useId()
  const [q, setQ] = useState('')
  const [gasiti, setGasiti] = useState<ProfesorRef[]>([])
  const [eroare, setEroare] = useState<string | null>(null)

  useEffect(() => {
    const text = q.trim()
    if (text.length < 2) {
      setGasiti([])
      return
    }
    let anulat = false
    const t = setTimeout(() => {
      api
        .get<{ profesori: ProfesorRef[] }>(`/api/eu/profesori?q=${encodeURIComponent(text)}`)
        .then((r) => {
          if (!anulat) {
            setGasiti(r.profesori)
            setEroare(null)
          }
        })
        .catch((e: Error) => !anulat && setEroare(e.message))
    }, 200)
    return () => {
      anulat = true
      clearTimeout(t)
    }
  }, [q])

  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1.5 block text-xs font-semibold text-ink">
        {eticheta}
      </label>
      <input
        id={id}
        type="search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="numele, ca în orar"
        autoComplete="off"
        className={INPUT}
      />
      {eroare && <p className="mt-1 text-xs text-coral">{eroare}</p>}
      {q.trim().length >= 2 && !eroare && (
        <ul className="mt-2 max-h-56 space-y-1 overflow-y-auto" aria-label="Profesori găsiți">
          {gasiti.length === 0 ? (
            <li className="text-xs text-ink-muted">niciun profesor cu numele acesta</li>
          ) : (
            gasiti.map((p) => (
              <li key={p.id}>
                <button
                  type="button"
                  onClick={() => onAlege(p)}
                  className="flex min-h-11 w-full items-center bg-surface-2 px-3 text-left text-sm text-ink hover:text-gold"
                >
                  {p.nume}
                </button>
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  )
}
