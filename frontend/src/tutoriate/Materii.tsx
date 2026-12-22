import { Camp, INPUT } from '../components/ui'
import { TIPURI_SALA, type PozitiePublica, type TipSala } from './api'

/* Alegerea materiilor din formularul de înscriere: la fiecare materie aleasă, nota obținută și
   sala de care are nevoie tutoriatul. O materie neeligibilă se poate alege doar cu o cerere de
   derogare (justificarea e obligatorie); motivul apare lângă ea. */

export type MaterieAleasa = { justificare: string; nota: string; tip_sala: TipSala | '' }
export type Alese = Record<number, MaterieAleasa>

export const NOUA: MaterieAleasa = { justificare: '', nota: '', tip_sala: '' }

/* Nota e validă între 1 și 10 (cu zecimale). */
export const notaValida = (n: string) => n.trim() !== '' && Number(n) >= 1 && Number(n) <= 10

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
    onChange(scos ? rest : { ...alese, [id]: NOUA })
  }
  const schimba = (id: number, v: Partial<MaterieAleasa>) => onChange({ ...alese, [id]: { ...alese[id], ...v } })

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
            {ales && (
              <div className="mt-2 flex flex-wrap gap-3 pl-6">
                <div className="w-36">
                  <Camp eticheta="Nota obținută">
                    <input
                      type="number"
                      inputMode="decimal"
                      min={1}
                      max={10}
                      step={0.01}
                      required
                      className={INPUT}
                      disabled={dezactivat}
                      value={alese[p.id].nota}
                      aria-invalid={alese[p.id].nota !== '' && !notaValida(alese[p.id].nota)}
                      onChange={(e) => schimba(p.id, { nota: e.target.value })}
                    />
                  </Camp>
                </div>
                <div className="w-52">
                  <Camp eticheta="Sala de care ai nevoie">
                    <select
                      className={INPUT}
                      required
                      disabled={dezactivat}
                      value={alese[p.id].tip_sala}
                      onChange={(e) => schimba(p.id, { tip_sala: e.target.value as TipSala | '' })}
                    >
                      <option value="">alege…</option>
                      {(Object.keys(TIPURI_SALA) as TipSala[]).map((t) => (
                        <option key={t} value={t}>
                          {TIPURI_SALA[t]}
                        </option>
                      ))}
                    </select>
                  </Camp>
                </div>
              </div>
            )}
            {ales && !p.eligibil && (
              <label className="mt-2 block">
                <span className="mb-1 block text-xs font-semibold text-ink">De ce ai putea ține acest tutoriat? (obligatoriu)</span>
                <textarea
                  className={`${INPUT} min-h-20`}
                  maxLength={4000}
                  disabled={dezactivat}
                  value={alese[p.id].justificare}
                  onChange={(e) => schimba(p.id, { justificare: e.target.value })}
                />
              </label>
            )}
          </li>
        )
      })}
    </ul>
  )
}
