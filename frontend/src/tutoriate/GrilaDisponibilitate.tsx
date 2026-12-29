import { useRef, useState, type KeyboardEvent } from 'react'
import { Buton } from '../components/ui'
import { Grila } from '../orar/Grila'
import type { Activitate } from '../orar/api'
import type { SlotDisponibilitate, StareSlot, Zi } from './api'

/* Grila de disponibilitate a unui tutore: zile × ore (8–9 … 20–21), cu trei stări. Un click (sau
   Space / Enter) trece prin liber → Nu pot → Nu prefer → liber. Fiecare celulă are aceeași mărime
   în orice stare (#46): un pătrat colorat cu un simbol (✓ / ✕ / ~), iar starea e scrisă în
   eticheta accesibilă și în legendă, nu doar prin culoare. Zilele pe rânduri, orele pe coloane
   (#51), ca în orarele site-ului; pe telefon grila se derulează orizontal, cu coloana zilelor
   fixă. Din tastatură: săgețile mută celula activă (roving tabindex). Valoarea = doar orele
   nedisponibile. */

type Stare = StareSlot | 'liber'

const URMATOAREA: Record<Stare, Stare> = { liber: 'nu_pot', nu_pot: 'nu_prefer', nu_prefer: 'liber' }

const ASPECT: Record<Stare, { text: string; semn: string; clase: string }> = {
  liber: { text: 'liber', semn: '✓', clase: 'bg-grass text-void hover:brightness-110' },
  nu_pot: { text: 'nu pot', semn: '✕', clase: 'bg-coral text-void' },
  nu_prefer: { text: 'nu prefer', semn: '~', clase: 'bg-gold text-void' },
}

const NUME_ZI: Record<Zi, string> = { Luni: 'Luni', Marti: 'Marți', Miercuri: 'Miercuri', Joi: 'Joi', Vineri: 'Vineri' }
const SCURT: Record<Zi, string> = { Luni: 'Lu', Marti: 'Ma', Miercuri: 'Mi', Joi: 'Jo', Vineri: 'Vi' }

/** Intervalul unui tutoriat (2 ore) care începe la `slot`. */
export const interval = (slot: number) => `${slot}–${slot + 2}`
/** O oră din grila de disponibilitate. */
export const intervalOra = (ora: number) => `${ora}–${ora + 1}`

export function GrilaDisponibilitate({
  zile,
  sloturi,
  valoare,
  onChange,
  ocupate,
  orar,
  dezactivat,
}: {
  zile: Zi[]
  sloturi: number[]
  valoare: SlotDisponibilitate[]
  onChange: (v: SlotDisponibilitate[]) => void
  /* sloturile ocupate de orarul propriu: punct de plecare („Nu pot”) */
  ocupate?: SlotDisponibilitate[]
  /* orarul propriu, pentru „Vezi orarul meu” (ce materie ar tăia un tutoriat ținut atunci) */
  orar?: Activitate[]
  dezactivat?: boolean
}) {
  const [veziOrar, setVeziOrar] = useState(false)
  const [activ, setActiv] = useState<[number, number]>([0, 0])
  const celule = useRef(new Map<string, HTMLButtonElement>())
  const stare = (zi: Zi, slot: number): Stare => valoare.find((v) => v.zi === zi && v.slot === slot)?.stare ?? 'liber'

  const comuta = (zi: Zi, slot: number) => {
    const noua = URMATOAREA[stare(zi, slot)]
    const rest = valoare.filter((v) => !(v.zi === zi && v.slot === slot))
    onChange(noua === 'liber' ? rest : [...rest, { zi, slot, stare: noua }])
  }

  // r = ziua (rândul), c = ora (coloana)
  const muta = (r: number, c: number) => {
    const rr = Math.max(0, Math.min(zile.length - 1, r))
    const cc = Math.max(0, Math.min(sloturi.length - 1, c))
    setActiv([rr, cc])
    celule.current.get(`${rr}-${cc}`)?.focus()
  }

  const tasta = (e: KeyboardEvent, r: number, c: number) => {
    const pasi: Record<string, [number, number]> = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }
    if (e.key in pasi) {
      e.preventDefault()
      muta(r + pasi[e.key][0], c + pasi[e.key][1])
    } else if (e.key === 'Home') {
      e.preventDefault()
      muta(r, 0)
    } else if (e.key === 'End') {
      e.preventDefault()
      muta(r, sloturi.length - 1)
    }
  }

  const nrNuPot = valoare.filter((v) => v.stare === 'nu_pot').length
  const nrNuPrefer = valoare.filter((v) => v.stare === 'nu_prefer').length

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-ink-muted" aria-hidden>
        {(['liber', 'nu_pot', 'nu_prefer'] as Stare[]).map((s) => (
          <span key={s} className="flex items-center gap-1.5">
            <span className={`pixel-frame-flat inline-flex h-5 w-5 items-center justify-center font-mono ${ASPECT[s].clase}`}>{ASPECT[s].semn}</span>
            {ASPECT[s].text}
          </span>
        ))}
        <span>Apasă pe o celulă ca să-i schimbi starea.</span>
      </div>
      <div className="relative overflow-x-auto">
        <table role="grid" aria-label="Disponibilitatea ta pe zile și ore" className="w-full min-w-[640px] table-fixed border-separate border-spacing-1 text-sm">
          <thead>
            <tr>
              <th scope="col" className="sticky left-0 z-10 w-12 bg-surface text-left text-xs font-normal text-ink-muted">
                <span className="sr-only">Ziua</span>
              </th>
              {sloturi.map((ora) => (
                <th key={ora} scope="col" className="text-center font-mono text-xs font-normal text-ink-muted">
                  <span aria-hidden>{ora}</span>
                  <span className="sr-only">{intervalOra(ora)}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {zile.map((zi, r) => (
              <tr key={zi}>
                <th scope="row" className="sticky left-0 z-10 bg-surface pr-1 text-left text-xs font-semibold text-ink">
                  <span aria-hidden>{SCURT[zi]}</span>
                  <span className="sr-only">{NUME_ZI[zi]}</span>
                </th>
                {sloturi.map((slot, c) => {
                  const s = stare(zi, slot)
                  const eActiv = activ[0] === r && activ[1] === c
                  return (
                    <td key={slot} role="gridcell" className="p-0">
                      <button
                        type="button"
                        ref={(el) => {
                          if (el) celule.current.set(`${r}-${c}`, el)
                          else celule.current.delete(`${r}-${c}`)
                        }}
                        tabIndex={eActiv ? 0 : -1}
                        disabled={dezactivat}
                        aria-label={`${NUME_ZI[zi]}, ${intervalOra(slot)}: ${ASPECT[s].text}`}
                        onClick={() => {
                          setActiv([r, c])
                          comuta(zi, slot)
                        }}
                        onKeyDown={(e) => tasta(e, r, c)}
                        className={`flex h-11 w-full items-center justify-center font-mono text-base focus:outline-2 focus:outline-offset-1 focus:outline-gold disabled:cursor-not-allowed ${ASPECT[s].clase}`}
                      >
                        <span aria-hidden>{ASPECT[s].semn}</span>
                      </button>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap items-center gap-3 text-xs text-ink-muted">
        <span role="status">
          {nrNuPot} „Nu pot” · {nrNuPrefer} „Nu prefer”
        </span>
        {!dezactivat && ocupate && ocupate.length > 0 && (
          <Buton
            onClick={() => {
              const peste = valoare.filter((v) => !ocupate.some((o) => o.zi === v.zi && o.slot === v.slot))
              onChange([...peste, ...ocupate])
            }}
          >
            Marchează orele din orarul meu
          </Buton>
        )}
        {orar && orar.length > 0 && (
          <Buton aria-expanded={veziOrar} onClick={() => setVeziOrar((v) => !v)}>
            {veziOrar ? 'Ascunde orarul meu' : 'Vezi orarul meu'}
          </Buton>
        )}
        {!dezactivat && valoare.length > 0 && <Buton onClick={() => onChange([])}>Golește</Buton>}
      </div>
      {veziOrar && orar && (
        <div className="space-y-2">
          <p className="text-xs text-ink-muted">Orarul tău din semestrul campaniei: vezi ce materie ar tăia un tutoriat ținut într-o anumită oră.</p>
          <Grila activitati={orar} context="grupa" estompeaza={() => false} />
        </div>
      )}
    </div>
  )
}
