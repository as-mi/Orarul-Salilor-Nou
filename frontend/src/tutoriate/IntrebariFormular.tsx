import { Camp, EroareCamp, INPUT } from '../components/ui'
import type { Intrebare, Raspunsuri } from './api'
import { eroareCamp, laIesire, type Atingere } from './validare'

/* Întrebările dinamice ale formularului de înscriere, cum le vede un student. Aceeași
   componentă e și previzualizarea din Form Builder (`dezactivat` = doar de privit). Cu `validare`,
   o întrebare obligatorie lăsată fără răspuns își arată eroarea sub ea (#60). */

const bifa = 'h-4 w-4 shrink-0 accent-[var(--color-accent)]'

export function IntrebariFormular({
  intrebari,
  raspunsuri,
  onChange,
  dezactivat,
  validare,
}: {
  intrebari: Intrebare[]
  raspunsuri: Raspunsuri
  onChange: (r: Raspunsuri) => void
  dezactivat?: boolean
  validare?: Atingere
}) {
  const faraRaspuns = new Set(lipsa(intrebari, raspunsuri).map((q) => q.id))
  const pune = (id: number, v: string | string[]) => onChange({ ...raspunsuri, [String(id)]: v })

  return (
    <div className="space-y-5">
      {intrebari.map((q) => {
        const v = raspunsuri[String(q.id)]
        const eticheta = `${q.text}${q.obligatorie ? ' *' : ''}`
        const cheie = `intrebare-${q.id}`
        if (q.tip === 'text') {
          return (
            <Camp key={q.id} eticheta={eticheta} eroare={eroareCamp(validare, cheie, faraRaspuns.has(q.id) ? 'Răspunsul e obligatoriu.' : null)}>
              <textarea
                className={`${INPUT} min-h-24`}
                maxLength={4000}
                required={q.obligatorie}
                disabled={dezactivat}
                value={typeof v === 'string' ? v : ''}
                onChange={(e) => pune(q.id, e.target.value)}
                onBlur={() => validare?.atinge(cheie)}
              />
            </Camp>
          )
        }
        const alese = Array.isArray(v) ? v : typeof v === 'string' && v ? [v] : []
        return (
          <fieldset key={q.id} className="min-w-0" onBlur={laIesire(validare, cheie)}>
            <legend className="mb-1.5 text-xs font-semibold text-ink">{eticheta}</legend>
            <div className="space-y-1.5">
              {q.optiuni.map((o) => (
                <label key={o} className="flex min-h-11 items-center gap-2 bg-canvas px-3 text-sm text-ink">
                  <input
                    type={q.tip === 'single' ? 'radio' : 'checkbox'}
                    name={`intrebare-${q.id}`}
                    className={bifa}
                    disabled={dezactivat}
                    checked={alese.includes(o)}
                    onChange={() =>
                      q.tip === 'single'
                        ? pune(q.id, o)
                        : pune(q.id, alese.includes(o) ? alese.filter((x) => x !== o) : [...alese, o])
                    }
                  />
                  {o}
                </label>
              ))}
            </div>
            {validare?.arata(cheie) && faraRaspuns.has(q.id) && <EroareCamp>Alege un răspuns.</EroareCamp>}
          </fieldset>
        )
      })}
    </div>
  )
}

/* Întrebările obligatorii fără răspuns (verificat și pe server). */
export function lipsa(intrebari: Intrebare[], raspunsuri: Raspunsuri): Intrebare[] {
  return intrebari.filter((q) => {
    if (!q.obligatorie) return false
    const v = raspunsuri[String(q.id)]
    return Array.isArray(v) ? v.length === 0 : !(v ?? '').trim()
  })
}
