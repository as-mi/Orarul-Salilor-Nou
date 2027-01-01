import { Camp, INPUT } from '../components/ui'
import { TIPURI_SALA_APLICATIE, type PozitiePublica, type TipSalaAplicatie } from './api'
import { eroareCamp, type Atingere } from './validare'

/* Alegerea materiilor din formularul de înscriere: la fiecare materie aleasă, nota obținută și
   sala de care are nevoie tutoriatul. Apar doar materiile la care studentul poate ține tutoriat
   (anii mai mici, în domeniul lui; INFO-EN e la comun cu INFO). Cu `validare`, fiecare câmp își
   arată eroarea sub el după ce e părăsit (#60). */

export type MaterieAleasa = { nota: string; tip_sala: TipSalaAplicatie | ''; profesor: string }
export type Alese = Record<number, MaterieAleasa>

export const NOUA: MaterieAleasa = { nota: '', tip_sala: '', profesor: '' }

/* Nota e validă între 1 și 10 (cu zecimale). */
export const notaValida = (n: string) => n.trim() !== '' && Number(n) >= 1 && Number(n) <= 10
export const MESAJ_NOTA = 'Nota trebuie să fie un număr între 1 și 10.'
/* O materie aleasă e completă: notă între 1 și 10, sala și profesorul. */
export const completa = (m: MaterieAleasa) => notaValida(m.nota) && m.tip_sala !== '' && m.profesor.trim().length >= 2

const eroareNota = (n: string) => (n.trim() === '' ? 'Scrie nota obținută la materie.' : notaValida(n) ? null : MESAJ_NOTA)
const eroareProfesor = (p: string) => (p.trim().length >= 2 ? null : 'Scrie profesorul la care ai obținut nota.')
const eroareSala = (s: string) => (s === '' ? 'Alege sala de care ai nevoie.' : null)

const bifa = 'mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-accent)]'

export function Materii({
  pozitii,
  alese,
  onChange,
  dezactivat,
  validare,
}: {
  pozitii: PozitiePublica[]
  alese: Alese
  onChange: (a: Alese) => void
  dezactivat?: boolean
  validare?: Atingere
}) {
  if (pozitii.length === 0) return <p className="text-sm text-ink-muted">Nicio materie la care să poți ține tutoriat (doar anii mai mici, la specializarea ta).</p>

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
              </span>
            </label>
            {ales && (
              <div className="mt-2 grid gap-3 sm:grid-cols-[9rem_minmax(0,1fr)_13rem] sm:pl-6">
                <div className="min-w-0">
                  <Camp
                    eticheta="Nota obținută"
                    eroare={
                      // o notă scrisă greșit se semnalează imediat; una lipsă, după ce câmpul e părăsit
                      alese[p.id].nota !== '' && !notaValida(alese[p.id].nota)
                        ? MESAJ_NOTA
                        : eroareCamp(validare, `nota-${p.id}`, eroareNota(alese[p.id].nota)) ?? null
                    }
                  >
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
                      onChange={(e) => schimba(p.id, { nota: e.target.value })}
                      onBlur={() => validare?.atinge(`nota-${p.id}`)}
                    />
                  </Camp>
                </div>
                <div className="min-w-0">
                  <Camp eticheta="Profesorul la care ai luat nota" eroare={eroareCamp(validare, `prof-${p.id}`, eroareProfesor(alese[p.id].profesor)) ?? null}>
                    <input
                      required
                      className={INPUT}
                      maxLength={120}
                      list={`profesori-${p.id}`}
                      disabled={dezactivat}
                      value={alese[p.id].profesor}
                      onChange={(e) => schimba(p.id, { profesor: e.target.value })}
                      onBlur={() => validare?.atinge(`prof-${p.id}`)}
                    />
                  </Camp>
                  <datalist id={`profesori-${p.id}`}>
                    {p.profesori.map((n) => (
                      <option key={n} value={n} />
                    ))}
                  </datalist>
                </div>
                <div className="min-w-0">
                  <Camp eticheta="Sala de care ai nevoie" eroare={eroareCamp(validare, `sala-${p.id}`, eroareSala(alese[p.id].tip_sala)) ?? null}>
                    <select
                      className={INPUT}
                      required
                      disabled={dezactivat}
                      value={alese[p.id].tip_sala}
                      onChange={(e) => schimba(p.id, { tip_sala: e.target.value as TipSalaAplicatie | '' })}
                      onBlur={() => validare?.atinge(`sala-${p.id}`)}
                    >
                      <option value="">alege…</option>
                      {(Object.keys(TIPURI_SALA_APLICATIE) as TipSalaAplicatie[]).map((t) => (
                        <option key={t} value={t}>
                          {TIPURI_SALA_APLICATIE[t]}
                        </option>
                      ))}
                    </select>
                  </Camp>
                </div>
              </div>
            )}
          </li>
        )
      })}
    </ul>
  )
}
