import { INPUT } from '../components/ui'
import type { PozitiePublica } from './api'

/* Alegerea materiilor din formularul de înscriere. O materie neeligibilă se poate alege doar
   cu o cerere de derogare (justificarea e obligatorie); motivul apare lângă ea. */

export type Alese = Record<number, { justificare: string }>

const bifa = 'mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-accent)]'

export function Materii({
  pozitii,
  alese,
  onChange,
  dezactivat,
}: {
  pozitii: PozitiePublica[]
  alese: Alese
  onChange: (a: Alese) => void
  dezactivat?: boolean
}) {
  if (pozitii.length === 0) return <p className="text-sm text-ink-muted">Nicio poziție deschisă încă.</p>

  const comuta = (id: number) => {
    const { [id]: scos, ...rest } = alese
    onChange(scos ? rest : { ...alese, [id]: { justificare: '' } })
  }

  return (
    <ul className="space-y-1.5">
      {pozitii.map((p) => {
        const ales = p.id in alese
        return (
          <li key={p.id} className="bg-canvas px-3 py-2">
            <label className="flex min-h-9 items-start gap-2 text-sm text-ink">
              <input type="checkbox" className={bifa} disabled={dezactivat} checked={ales} onChange={() => comuta(p.id)} />
              <span className="min-w-0">
                <span className="block">
                  {p.materie} <span className="text-ink-muted">· {p.specializare}, anul {p.an_studiu}</span>
                </span>
                {!p.eligibil && (
                  <span className="block text-xs text-gold">
                    {p.motiv} {ales ? 'Ceri o derogare:' : 'Bifează ca să ceri o derogare.'}
                  </span>
                )}
              </span>
            </label>
            {ales && !p.eligibil && (
              <label className="mt-2 block">
                <span className="mb-1 block text-xs font-semibold text-ink">De ce ai putea ține acest tutoriat? (obligatoriu)</span>
                <textarea
                  className={`${INPUT} min-h-20`}
                  maxLength={4000}
                  disabled={dezactivat}
                  value={alese[p.id].justificare}
                  onChange={(e) => onChange({ ...alese, [p.id]: { justificare: e.target.value } })}
                />
              </label>
            )}
          </li>
        )
      })}
    </ul>
  )
}
