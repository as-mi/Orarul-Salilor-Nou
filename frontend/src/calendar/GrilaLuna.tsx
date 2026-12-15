import { useState, type ReactNode } from 'react'
import { Insigna } from '../components/ui'
import { linkRuta } from '../lib/ruta'
import { CATEGORII, ZILE_SCURT, azi, dataLunga, inZi, interval, oraScurta, zileIntre, ziSaptamana, type Eveniment, type Luna } from './api'
import { Fereastra } from './Fereastra'

const PE_ZI = 3

/* Grila unei luni, ca în calendarul de pe site-ul vechi, dar în stilul pixel:
   coloana „Săpt.” cu numărul academic (bară accent pe săptămânile impare), Lu–Du,
   weekend nuanțat, ziua de azi marcată. Pe telefon devine o listă pe zile.
   `onZi` (admin) face zilele clicabile; click pe eveniment → `onEveniment` sau detaliile lui. */
export function GrilaLuna({ luna, onZi, onEveniment }: {
  luna: Luna
  onZi?: (zi: string) => void
  onEveniment?: (e: Eveniment) => void
}) {
  const [detalii, setDetalii] = useState<Eveniment | null>(null)
  const [ziDeschisa, setZiDeschisa] = useState<string | null>(null)
  const deschide = (e: Eveniment) => (onEveniment ? onEveniment(e) : setDetalii(e))
  const azi_ = azi()
  const zile = zileIntre(luna.start, luna.sfarsit)
  const dinZi = (zi: string) => luna.evenimente.filter((e) => inZi(e, zi))
  const inLuna = (zi: string) => zi.slice(0, 7) === luna.luna

  return (
    <>
      {/* desktop: grila */}
      <div className="pixel-frame hidden overflow-hidden bg-surface md:block">
        <div className="grid grid-cols-[3.75rem_repeat(7,minmax(0,1fr))] border-b-[3px] border-line bg-surface-2">
          <div className="hud px-1 py-2 text-center text-[0.7rem] text-ink-muted">Săpt.</div>
          {ZILE_SCURT.map((z, i) => (
            <div key={z} className={`hud border-l-2 border-line px-2 py-2 text-xs ${i >= 5 ? 'text-accent' : 'text-ink-muted'}`}>
              {z}
            </div>
          ))}
        </div>
        {luna.saptamani.map((s, r) => (
          <div key={s.luni} className={`grid grid-cols-[3.75rem_repeat(7,minmax(0,1fr))] ${r > 0 ? 'border-t-2 border-line' : ''}`}>
            <div
              className={`flex flex-col items-center justify-center gap-0.5 border-l-4 ${s.paritate === 'SI' ? 'border-accent' : 'border-transparent'}`}
              title={s.numar ? `Săptămâna ${s.numar}, ${s.paritate === 'SI' ? 'impară' : 'pară'}` : 'În afara semestrului'}
            >
              <span className="font-display text-2xl leading-none text-ink">{s.numar ?? '–'}</span>
              {s.paritate && <span className={`text-[0.65rem] ${s.paritate === 'SI' ? 'text-accent' : 'text-ink-muted'}`}>{s.paritate === 'SI' ? 'IMP' : 'PAR'}</span>}
            </div>
            {zile.slice(r * 7, r * 7 + 7).map((zi) => {
              const evs = dinZi(zi)
              const weekend = ziSaptamana(zi) >= 5
              const Celula = onZi ? 'button' : 'div'
              return (
                <div key={zi} className={`relative min-h-28 border-l-2 border-line ${weekend ? 'bg-canvas/60' : ''} ${inLuna(zi) ? '' : 'opacity-45'}`}>
                  <Celula
                    {...(onZi ? { type: 'button' as const, onClick: () => onZi(zi), 'aria-label': `Eveniment nou, ${dataLunga(zi)}` } : {})}
                    className={`absolute inset-0 ${onZi ? 'hover:bg-surface-2/70 focus-visible:bg-surface-2/70' : ''}`}
                  />
                  <div className="pointer-events-none relative p-1.5">
                    <span
                      className={`inline-flex h-6 min-w-6 items-center justify-center px-1 font-mono text-sm ${
                        zi === azi_ ? 'pixel-frame-flat bg-accent text-void [--px-c:var(--color-accent-strong)]' : 'text-ink-muted'
                      }`}
                    >
                      {Number(zi.slice(8))}
                    </span>
                    <ul className="mt-1 space-y-1">
                      {evs.slice(0, PE_ZI).map((e) => (
                        <li key={e.id}>
                          <BaraEveniment e={e} zi={zi} onClick={() => deschide(e)} />
                        </li>
                      ))}
                      {evs.length > PE_ZI && (
                        <li>
                          <button
                            type="button"
                            onClick={() => setZiDeschisa(zi)}
                            className="pointer-events-auto px-1 text-xs text-accent hover:text-accent-strong"
                          >
                            +{evs.length - PE_ZI} încă
                          </button>
                        </li>
                      )}
                    </ul>
                  </div>
                </div>
              )
            })}
          </div>
        ))}
      </div>

      {/* telefon: agenda lunii */}
      <div className="space-y-3 md:hidden">
        {zile.filter((zi) => inLuna(zi) && (dinZi(zi).length > 0 || zi === azi_)).map((zi) => (
          <section key={zi} className="pixel-frame bg-surface p-3">
            <h3 className={`hud mb-2 text-xs ${zi === azi_ ? 'text-accent' : 'text-ink-muted'}`}>
              {dataLunga(zi)}
              {zi === azi_ && ' · azi'}
            </h3>
            {dinZi(zi).length === 0 ? (
              <p className="text-sm text-ink-muted">Niciun eveniment.</p>
            ) : (
              <ul className="space-y-1.5">
                {dinZi(zi).map((e) => (
                  <li key={e.id}>
                    <BaraEveniment e={e} zi={zi} mare onClick={() => deschide(e)} />
                  </li>
                ))}
              </ul>
            )}
          </section>
        ))}
        {onZi && (
          <button type="button" onClick={() => onZi(azi_.slice(0, 7) === luna.luna ? azi_ : `${luna.luna}-01`)} className="text-sm text-accent underline decoration-dotted underline-offset-4">
            + eveniment nou
          </button>
        )}
        {!luna.evenimente.some((e) => zile.some((zi) => inLuna(zi) && inZi(e, zi))) && (
          <p className="text-sm text-ink-muted">Niciun eveniment luna aceasta.</p>
        )}
      </div>

      <Legenda />

      <Fereastra titlu={detalii?.titlu ?? ''} deschisa={detalii !== null} onInchide={() => setDetalii(null)}>
        {detalii && <DetaliiEveniment e={detalii} />}
      </Fereastra>
      <Fereastra titlu={ziDeschisa ? dataLunga(ziDeschisa) : ''} deschisa={ziDeschisa !== null} onInchide={() => setZiDeschisa(null)}>
        {ziDeschisa && (
          <ul className="space-y-1.5">
            {dinZi(ziDeschisa).map((e) => (
              <li key={e.id}>
                <BaraEveniment
                  e={e}
                  zi={ziDeschisa}
                  mare
                  onClick={() => {
                    setZiDeschisa(null)
                    deschide(e)
                  }}
                />
              </li>
            ))}
          </ul>
        )}
      </Fereastra>
    </>
  )
}

function BaraEveniment({ e, zi, mare, onClick }: { e: Eveniment; zi: string; mare?: boolean; onClick: () => void }) {
  const c = CATEGORII[e.categorie].culoare
  const ora = oraScurta(e, zi)
  return (
    <button
      type="button"
      onClick={onClick}
      title={`${e.titlu} · ${interval(e)}`}
      style={{ borderLeftColor: c }}
      className={`pointer-events-auto flex w-full items-center gap-1.5 border-l-[3px] bg-canvas text-left text-ink hover:bg-navy ${
        mare ? 'min-h-11 px-3 py-2 text-base' : 'px-1.5 py-0.5 text-xs'
      }`}
    >
      {ora && <span className="shrink-0 font-mono text-ink-muted">{ora}</span>}
      <span className="min-w-0 flex-1 truncate">{e.titlu}</span>
      {!e.public && (
        <span className="shrink-0 font-mono text-[0.65rem] text-ink-muted" title="Privat">
          ◆
        </span>
      )}
    </button>
  )
}

export function DetaliiEveniment({ e, actiuni }: { e: Eveniment; actiuni?: ReactNode }) {
  const cat = CATEGORII[e.categorie]
  return (
    <div className="space-y-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="pixel-frame-flat px-2 py-0.5 text-xs text-void" style={{ background: cat.culoare, ['--px-c' as string]: cat.culoare }}>
          {cat.titlu}
        </span>
        {e.public ? (
          <Insigna ton="ok">public</Insigna>
        ) : (
          e.publicuri.map((p) => (
            <Insigna key={`${p.tip}:${p.valoare}`} ton="avertisment">
              {p.eticheta}
            </Insigna>
          ))
        )}
      </div>
      <p className="text-ink">{interval(e)}</p>
      {(e.sala || e.loc) && (
        <p className="text-ink-muted">
          Loc:{' '}
          {e.sala ? (
            <a href={linkRuta('sala', e.sala.slug)} className="text-accent underline decoration-dotted underline-offset-4 hover:text-accent-strong">
              {e.sala.nume}
            </a>
          ) : (
            <span className="text-ink">{e.loc}</span>
          )}
        </p>
      )}
      {e.descriere && <p className="whitespace-pre-line text-ink">{e.descriere}</p>}
      {actiuni}
    </div>
  )
}

function Legenda() {
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-ink-muted">
      {Object.values(CATEGORII).map((c) => (
        <span key={c.titlu} className="inline-flex items-center gap-2">
          <span className="h-3 w-3" style={{ background: c.culoare }} aria-hidden />
          {c.titlu}
        </span>
      ))}
      <span className="inline-flex items-center gap-2">
        <span className="font-mono" aria-hidden>
          ◆
        </span>
        privat
      </span>
      <span className="inline-flex items-center gap-2">
        <span className="h-3 w-1 bg-accent" aria-hidden />
        săptămână impară
      </span>
    </div>
  )
}
