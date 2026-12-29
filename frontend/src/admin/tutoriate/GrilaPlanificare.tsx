import { interval } from '../../tutoriate/GrilaDisponibilitate'
import { LockIcon } from '../../components/icons'
import { TIPURI_SALA, type Conflict, type Sedinta, type TipSala, type TutoriatPropus, type Varianta, type Zi } from '../../tutoriate/api'

/* Grila săptămânii cu tutoriatele propuse: ședințele aceleiași materii din același slot formează
   un tutoriat (1–3 tutori). Zilele pe rânduri, orele pe coloane (#51): un tutoriat e un bloc de
   2 ore pe axa 8–21, iar cele care se suprapun stau pe benzi, unul sub altul. Roșu = conflict (al
   unui tutor sau lipsă de sală într-una dintre orele lui). */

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

const PRIMA_ORA = 8
const NR_ORE = 13 // 8–21
const DURATA = 2

/* Benzile unei zile: fiecare tutoriat pe prima bandă în care nu se suprapune cu altul. */
function benzi(lista: Tutoriat[]): Tutoriat[][] {
  const rez: Tutoriat[][] = []
  for (const t of [...lista].sort((a, b) => a.slot - b.slot || a.materie.localeCompare(b.materie, 'ro'))) {
    const banda = rez.find((b) => b[b.length - 1].slot + DURATA <= t.slot)
    if (banda) banda.push(t)
    else rez.push([t])
  }
  return rez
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
  const oreFaraSala = new Set(conflicte.filter((c) => c.id_pozitie === 0).map((c) => `${c.zi}-${c.slot}`))
  const coloane = { gridTemplateColumns: `repeat(${NR_ORE}, minmax(0, 1fr))` }
  return (
    <div className="relative overflow-x-auto">
      <div className="min-w-[900px] space-y-1 text-sm">
        <div className="flex gap-1">
          <div className="w-20 shrink-0" />
          <div className="grid flex-1 gap-1" style={coloane} aria-hidden>
            {Array.from({ length: NR_ORE }, (_, i) => (
              <div key={i} className="font-mono text-xs text-ink-muted">
                {PRIMA_ORA + i}
              </div>
            ))}
          </div>
        </div>
        {ZILE.map((zi) => {
          const randuri = benzi(tutoriate.filter((t) => t.zi === zi))
          return (
            <div key={zi} className="flex gap-1">
              <div className="w-20 shrink-0 py-1 text-xs font-semibold text-ink">{NUME_ZI[zi]}</div>
              <div className="min-h-14 flex-1 space-y-1 bg-canvas p-1">
                {randuri.map((banda, i) => (
                  <div key={i} className="grid gap-1" style={coloane}>
                    {banda.map((t) => {
                      const rau = cuConflict.has(t.cheie) || Array.from({ length: DURATA }, (_, h) => `${zi}-${t.slot + h}`).some((k) => oreFaraSala.has(k))
                      return (
                        <button
                          key={t.cheie}
                          type="button"
                          aria-pressed={ales === t.cheie}
                          onClick={() => onAlege(t.cheie)}
                          style={{ gridColumn: `${t.slot - PRIMA_ORA + 1} / span ${DURATA}` }}
                          className={`block min-w-0 px-1.5 py-1 text-left text-xs leading-tight ${
                            ales === t.cheie ? 'pixel-frame-flat bg-accent text-void' : rau ? 'bg-coral text-void' : 'bg-surface-2 text-ink hover:text-gold'
                          }`}
                        >
                          <span className="flex items-center gap-1 font-semibold">
                            {t.fixat && <LockIcon className="h-3 w-3 shrink-0" aria-label="fixat" />}
                            <span className="truncate">{t.materie}</span>
                          </span>
                          <span className="block font-mono opacity-80">{interval(t.slot)}</span>
                          {t.sedinte.map((s) => (
                            <span key={s.id_tutor} className="block truncate">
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
                ))}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
