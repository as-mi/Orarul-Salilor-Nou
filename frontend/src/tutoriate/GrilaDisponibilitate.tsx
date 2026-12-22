import { useRef, useState, type KeyboardEvent } from 'react'
import { Buton } from '../components/ui'
import type { SlotDisponibilitate, StareSlot, Zi } from './api'

/* Grila de disponibilitate a unui tutore: zile × sloturi de 2 ore, cu trei stări. Un click (sau
   Space / Enter) trece prin disponibil → Nu pot → Nu prefer → disponibil. Fiecare stare are și text,
   nu doar culoare. Din tastatură: săgețile mută celula activă (roving tabindex). Pe telefon grila
   se derulează orizontal, cu coloana orelor fixă. Valoarea = doar sloturile nedisponibile. */

type Stare = StareSlot | 'liber'

const URMATOAREA: Record<Stare, Stare> = { liber: 'nu_pot', nu_pot: 'nu_prefer', nu_prefer: 'liber' }

const ASPECT: Record<Stare, { text: string; clase: string }> = {
  liber: { text: 'liber', clase: 'bg-canvas text-ink-muted hover:bg-surface-2' },
  nu_pot: { text: 'nu pot', clase: 'bg-coral text-void' },
  nu_prefer: { text: 'nu prefer', clase: 'bg-gold text-void' },
}

const NUME_ZI: Record<Zi, string> = { Luni: 'Luni', Marti: 'Marți', Miercuri: 'Miercuri', Joi: 'Joi', Vineri: 'Vineri' }
const SCURT: Record<Zi, string> = { Luni: 'Lu', Marti: 'Ma', Miercuri: 'Mi', Joi: 'Jo', Vineri: 'Vi' }

export const interval = (slot: number) => `${slot}–${slot + 2}`

export function GrilaDisponibilitate({
  zile,
  sloturi,
  valoare,
  onChange,
  ocupate,
  dezactivat,
}: {
  zile: Zi[]
  sloturi: number[]
  valoare: SlotDisponibilitate[]
  onChange: (v: SlotDisponibilitate[]) => void
  /* sloturile ocupate de orarul propriu: punct de plecare („Nu pot”) */
  ocupate?: SlotDisponibilitate[]
  dezactivat?: boolean
}) {
  const [activ, setActiv] = useState<[number, number]>([0, 0])
  const celule = useRef(new Map<string, HTMLButtonElement>())
  const stare = (zi: Zi, slot: number): Stare => valoare.find((v) => v.zi === zi && v.slot === slot)?.stare ?? 'liber'

  const comuta = (zi: Zi, slot: number) => {
    const noua = URMATOAREA[stare(zi, slot)]
    const rest = valoare.filter((v) => !(v.zi === zi && v.slot === slot))
    onChange(noua === 'liber' ? rest : [...rest, { zi, slot, stare: noua }])
  }

  const muta = (r: number, c: number) => {
    const rr = Math.max(0, Math.min(sloturi.length - 1, r))
    const cc = Math.max(0, Math.min(zile.length - 1, c))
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
      muta(r, zile.length - 1)
    }
  }

  const nrNuPot = valoare.filter((v) => v.stare === 'nu_pot').length
  const nrNuPrefer = valoare.filter((v) => v.stare === 'nu_prefer').length

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-ink-muted" aria-hidden>
        {(['liber', 'nu_pot', 'nu_prefer'] as Stare[]).map((s) => (
          <span key={s} className="flex items-center gap-1.5">
            <span className={`pixel-frame-flat inline-block px-1.5 font-mono ${ASPECT[s].clase}`}>{ASPECT[s].text}</span>
          </span>
        ))}
        <span>Apasă pe o celulă ca să-i schimbi starea.</span>
      </div>
      <div className="overflow-x-auto">
        <table role="grid" aria-label="Disponibilitatea ta pe zile și ore" className="w-full min-w-[420px] border-separate border-spacing-1 text-sm">
          <thead>
            <tr>
              <th scope="col" className="sticky left-0 z-10 w-16 bg-surface text-left text-xs font-normal text-ink-muted">
                <span className="sr-only">Ora</span>
              </th>
              {zile.map((z) => (
                <th key={z} scope="col" className="text-center text-xs font-semibold text-ink">
                  <span className="hidden sm:inline">{NUME_ZI[z]}</span>
                  <span className="sm:hidden" aria-hidden>
                    {SCURT[z]}
                  </span>
                  <span className="sr-only sm:hidden">{NUME_ZI[z]}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sloturi.map((slot, r) => (
              <tr key={slot}>
                <th scope="row" className="sticky left-0 z-10 bg-surface pr-2 text-left font-mono text-sm font-normal text-ink-muted">
                  {interval(slot)}
                </th>
                {zile.map((zi, c) => {
                  const s = stare(zi, slot)
                  const eActiv = activ[0] === r && activ[1] === c
                  return (
                    <td key={zi} role="gridcell" className="p-0">
                      <button
                        type="button"
                        ref={(el) => {
                          if (el) celule.current.set(`${r}-${c}`, el)
                          else celule.current.delete(`${r}-${c}`)
                        }}
                        tabIndex={eActiv ? 0 : -1}
                        disabled={dezactivat}
                        aria-label={`${NUME_ZI[zi]}, ${interval(slot)}: ${ASPECT[s].text}`}
                        onClick={() => {
                          setActiv([r, c])
                          comuta(zi, slot)
                        }}
                        onKeyDown={(e) => tasta(e, r, c)}
                        className={`flex min-h-11 w-full items-center justify-center px-1 font-mono text-xs focus:outline-2 focus:outline-offset-1 focus:outline-gold disabled:cursor-not-allowed ${ASPECT[s].clase}`}
                      >
                        {ASPECT[s].text}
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
        {!dezactivat && valoare.length > 0 && <Buton onClick={() => onChange([])}>Golește</Buton>}
      </div>
    </div>
  )
}
