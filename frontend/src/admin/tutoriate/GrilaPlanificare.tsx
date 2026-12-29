import { interval } from '../../tutoriate/GrilaDisponibilitate'
import { LockIcon } from '../../components/icons'
import { TIPURI_SALA, type Conflict, type Sedinta, type TipSala, type TutoriatPropus, type Varianta, type Zi } from '../../tutoriate/api'

/* Grila săptămânii cu tutoriatele propuse: ședințele aceleiași materii din același slot formează
   un tutoriat (1–3 tutori). Roșu = conflict (al unui tutor sau lipsă de sală în slot). */

export const ZILE: Zi[] = ['Luni', 'Marti', 'Miercuri', 'Joi', 'Vineri']
export const NUME_ZI: Record<Zi, string> = { Luni: 'Luni', Marti: 'Marți', Miercuri: 'Miercuri', Joi: 'Joi', Vineri: 'Vineri' }
/** Începuturile tutoriatelor (2 ore, la orice oră): 8–10 … 19–21 (#46). */
export const SLOTURI = Array.from({ length: 12 }, (_, i) => 8 + i)
/** Orele grilei de disponibilitate: 8–9 … 20–21. */
export const ORE = Array.from({ length: 13 }, (_, i) => 8 + i)

export type Tutoriat = {
  cheie: string
  id_pozitie: number
  materie: string
  zi: Zi
  slot: number
  sedinte: Sedinta[]
  fixat: boolean
  conflicte: number
  tip_sala: TipSala
  rezerve: Varianta[]
}

export const cheieTutoriat = (x: { id_pozitie: number; zi: Zi; slot: number }) => `${x.id_pozitie}-${x.zi}-${x.slot}`

/* Ședințele grupate pe tutoriat, cu tipul sălii și rezervele din ultima verificare. */
export function grupeaza(sedinte: Sedinta[], propuse: TutoriatPropus[]): Tutoriat[] {
  const info = new Map(propuse.map((t) => [cheieTutoriat(t), t]))
  const grupuri = new Map<string, Sedinta[]>()
  for (const s of sedinte) grupuri.set(cheieTutoriat(s), [...(grupuri.get(cheieTutoriat(s)) ?? []), s])
  return [...grupuri.entries()].map(([cheie, lista]) => ({
    cheie,
    id_pozitie: lista[0].id_pozitie,
    materie: lista[0].materie,
    zi: lista[0].zi,
    slot: lista[0].slot,
    sedinte: lista,
    fixat: lista.every((s) => s.fixata),
    conflicte: lista[0].conflicte,
    tip_sala: info.get(cheie)?.tip_sala ?? 'seminar',
    rezerve: info.get(cheie)?.rezerve ?? [],
  }))
}

export function GrilaPlanificare({
  tutoriate,
  conflicte,
  ales,
  onAlege,
}: {
  tutoriate: Tutoriat[]
  conflicte: Conflict[]
  ales: string | null
  onAlege: (k: string) => void
}) {
  const cuConflict = new Set(conflicte.filter((c) => c.id_pozitie !== 0).map((c) => cheieTutoriat(c)))
  const sloturiFaraSala = new Set(conflicte.filter((c) => c.id_pozitie === 0).map((c) => `${c.zi}-${c.slot}`))
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] border-separate border-spacing-1 text-sm">
        <thead>
          <tr>
            <th scope="col" className="w-16 text-left text-xs font-normal text-ink-muted">
              <span className="sr-only">Ora</span>
            </th>
            {ZILE.map((z) => (
              <th key={z} scope="col" className="text-center text-xs font-semibold text-ink">
                {NUME_ZI[z]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {SLOTURI.map((slot) => (
            <tr key={slot}>
              <th scope="row" className="pr-2 text-left align-top font-mono text-sm font-normal text-ink-muted">
                {interval(slot)}
              </th>
              {ZILE.map((zi) => (
                <td key={zi} className="h-14 bg-canvas p-1 align-top">
                  <div className="space-y-1">
                    {tutoriate
                      .filter((t) => t.zi === zi && t.slot === slot)
                      .map((t) => {
                        const rau = cuConflict.has(t.cheie) || sloturiFaraSala.has(`${zi}-${slot}`)
                        return (
                          <button
                            key={t.cheie}
                            type="button"
                            aria-pressed={ales === t.cheie}
                            onClick={() => onAlege(t.cheie)}
                            className={`block w-full px-1.5 py-1 text-left text-xs leading-tight ${
                              ales === t.cheie ? 'pixel-frame-flat bg-accent text-void' : rau ? 'bg-coral text-void' : 'bg-surface-2 text-ink hover:text-gold'
                            }`}
                          >
                            <span className="flex items-center gap-1 font-semibold">
                              {t.fixat && <LockIcon className="h-3 w-3 shrink-0" aria-label="fixat" />}
                              {t.materie}
                            </span>
                            {t.sedinte.map((s) => (
                              <span key={s.id_tutor} className="block">
                                {s.tutor}
                              </span>
                            ))}
                            <span className="block opacity-80">{TIPURI_SALA[t.tip_sala]}</span>
                            {t.conflicte > 0 && <span className="block opacity-80">{t.conflicte} grupe cu oră</span>}
                            {rau && <span className="sr-only">, are conflict</span>}
                          </button>
                        )
                      })}
                  </div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
