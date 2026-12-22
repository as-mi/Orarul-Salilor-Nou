import { useEffect, useState, type ReactNode } from 'react'
import { LegendaExtensibila } from '../components/ui'
import { DepartamenteEveniment } from '../components/Departament'
import { useDepartamente } from '../lib/departamente'
import { CalendarIcon, LinkIcon } from '../components/icons'
import { linkRuta } from '../lib/ruta'
import {
  CATEGORII, ZILE_SCURT, culoareEveniment, azi, dataLunga, inZi, interval, linkEveniment, linkGoogleCalendar, linkHarta, locScurt, oraScurta, rezumatPublicuri,
  zileIntre, ziSaptamana,
  type Eveniment, type Luna,
} from './api'
import { Fereastra } from './Fereastra'

const PE_ZI = 3

/* Titlul complet, arătat la hover peste o bară din grilă (când e tăiat sau e continuarea unei benzi). */
type Indiciu = { e: Eveniment; ora: string | null; x: number; y: number; w: number }
type OnIndiciu = (i: Indiciu | null) => void

/* La hover / focus: dacă titlul barei nu încape (sau bara n-are titlu), arată-l întreg. */
function arataDacaTaiat(el: HTMLElement, e: Eveniment, ora: string | null, onIndiciu: OnIndiciu, mereu = false) {
  const t = el.querySelector<HTMLElement>('[data-titlu]')
  if (!mereu && t && t.scrollWidth <= t.clientWidth) return
  const r = el.getBoundingClientRect()
  onIndiciu({ e, ora, x: r.left, y: r.top, w: r.width })
}

/* O bucată dintr-o bandă: evenimentul `e` în ziua `zi`, pe rândul `banda` al săptămânii. */
type Bucata = {
  e: Eveniment
  /* continuă din ziua de dinainte / în ziua de după, în aceeași săptămână (banda se lipește) */
  stanga: boolean
  dreapta: boolean
  /* prima bucată din săptămână: aici stă titlul, întins peste `zile` zile */
  inceput: boolean
  zile: number
  /* ține mai multe zile (și peste săptămâni): bandă nuanțată în culoarea categoriei */
  lung: boolean
}

/* Rândurile unei săptămâni: fiecare eveniment primește un rând (bandă) pe care îl păstrează în
   toate zilele lui, ca evenimentele pe mai multe zile să se vadă ca o singură bandă continuă.
   Întâi cele care încep mai devreme, apoi cele mai lungi. Rezultatul: pe fiecare zi, rândurile
   ei (null = rând liber, păstrat ca benzile să rămână aliniate). */
function benzi(zile: string[], evenimente: Eveniment[]): (Bucata | null)[][] {
  const pozitii = evenimente
    .map((e, ordine) => {
      const ale = zile.map((z, i) => (inZi(e, z) ? i : -1)).filter((i) => i >= 0)
      return ale.length ? { e, ordine, prima: ale[0], ultima: ale[ale.length - 1] } : null
    })
    .filter((x): x is { e: Eveniment; ordine: number; prima: number; ultima: number } => !!x)
    .sort((a, b) => a.prima - b.prima || b.ultima - b.prima - (a.ultima - a.prima) || a.ordine - b.ordine)
  const rez: (Bucata | null)[][] = zile.map(() => [])
  for (const x of pozitii) {
    let banda = 0
    while (zile.some((_, i) => i >= x.prima && i <= x.ultima && rez[i][banda])) banda++
    const lung = x.ultima > x.prima || inZi(x.e, ziAlaturata(zile[x.prima], -1)) || inZi(x.e, ziAlaturata(zile[x.ultima], 1))
    for (let i = x.prima; i <= x.ultima; i++) {
      while (rez[i].length <= banda) rez[i].push(null)
      rez[i][banda] = { e: x.e, stanga: i > x.prima, dreapta: i < x.ultima, inceput: i === x.prima, zile: x.ultima - x.prima + 1, lung }
    }
  }
  return rez
}

function ziAlaturata(zi: string, n: number): string {
  const d = new Date(`${zi}T12:00`)
  d.setDate(d.getDate() + n)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/* Grila unei luni, ca în calendarul de pe site-ul vechi, dar în stilul pixel:
   coloana „Săpt.” cu numărul academic (bară accent pe săptămânile impare), Lu–Du,
   weekend nuanțat, ziua de azi marcată. Pe telefon devine o listă pe zile.
   `onZi` (admin) face zilele clicabile; click pe eveniment → `onEveniment` sau detaliile lui.
   `onAlege` (calendarul public, pentru cine poate adăuga evenimente): click pe o zi o alege, `ales`. */
export function GrilaLuna({ luna, onZi, ales, onAlege, onEveniment, onModifica, deschis, onInchis }: {
  luna: Luna
  /* cine poate modifica evenimente: „Modifică evenimentul” în fereastra lui */
  onModifica?: (e: Eveniment) => void
  onZi?: (zi: string) => void
  ales?: string | null
  onAlege?: (zi: string) => void
  onEveniment?: (e: Eveniment) => void
  /* id-ul evenimentului de deschis (din linkul „?e=12”) */
  deschis?: string | null
  onInchis?: () => void
}) {
  const [detalii, setDetalii] = useState<Eveniment | null>(null)
  useEffect(() => {
    if (deschis) setDetalii(luna.evenimente.find((e) => String(e.id) === deschis) ?? null)
  }, [deschis, luna])
  const [ziDeschisa, setZiDeschisa] = useState<string | null>(null)
  const [trecute, setTrecute] = useState(false)
  // telefon: ziua apăsată în luna mică (pentru cine planifică, e chiar ziua aleasă)
  const [ziTel, setZiTel] = useState<string | null>(null)
  const [indiciu, setIndiciu] = useState<Indiciu | null>(null)
  useEffect(() => {
    if (!indiciu) return
    const ascunde = () => setIndiciu(null)
    window.addEventListener('scroll', ascunde, true)
    window.addEventListener('resize', ascunde)
    return () => {
      window.removeEventListener('scroll', ascunde, true)
      window.removeEventListener('resize', ascunde)
    }
  }, [indiciu])
  const deschide = (e: Eveniment) => (onEveniment ? onEveniment(e) : setDetalii(e))
  const azi_ = azi()
  const zile = zileIntre(luna.start, luna.sfarsit)
  const dinZi = (zi: string) => luna.evenimente.filter((e) => inZi(e, zi))
  const inLuna = (zi: string) => zi.slice(0, 7) === luna.luna
  const ziAleasaTel = onAlege ? (ales ?? null) : ziTel && inLuna(ziTel) ? ziTel : luna.luna === azi_.slice(0, 7) ? azi_ : null
  const alegeTel = (zi: string) => (onAlege ? onAlege(zi) : setZiTel(zi))

  return (
    <>
      {/* desktop: titlul complet al barei de sub mouse, peste ea (poziție fixă: iese din celulă și din cadru) */}
      {indiciu && (
        <div
          role="tooltip"
          className="pointer-events-none fixed z-50 flex min-h-5 items-center gap-1.5 px-1.5 py-0.5 text-xs text-ink shadow-[0_4px_0_rgba(0,0,0,0.45)] outline outline-2 outline-line"
          style={{
            left: indiciu.x,
            top: indiciu.y,
            minWidth: indiciu.w,
            maxWidth: `min(32rem, calc(100vw - ${indiciu.x}px - 8px))`,
            background: `color-mix(in srgb, ${culoareEveniment(indiciu.e)} 24%, var(--color-canvas))`,
          }}
        >
          <span aria-hidden="true" className="h-2 w-2 shrink-0" style={{ background: culoareEveniment(indiciu.e) }} />
          {indiciu.ora && <span className="shrink-0 font-mono text-ink-muted">{indiciu.ora}</span>}
          <span className="break-words">{indiciu.e.titlu}</span>
        </div>
      )}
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
              className="flex flex-col items-center justify-center gap-0.5"
              title={s.numar ? `Săptămâna ${s.numar}, ${s.paritate === 'SI' ? 'impară' : 'pară'}` : 'În afara semestrului'}
            >
              <span className="font-display text-2xl leading-none text-ink">{s.numar ?? '–'}</span>
              {s.paritate && <span className={`text-[0.65rem] ${s.paritate === 'SI' ? 'text-accent' : 'text-ink-muted'}`}>{s.paritate === 'SI' ? 'IMP' : 'PAR'}</span>}
            </div>
            {(() => {
              const saptamana = zile.slice(r * 7, r * 7 + 7)
              const randuri = benzi(saptamana, luna.evenimente)
              return saptamana.map((zi, iz) => {
              const evs = dinZi(zi)
              const vizibile = randuri[iz].slice(0, PE_ZI)
              const ascunse = randuri[iz].slice(PE_ZI).filter(Boolean).length
              const weekend = ziSaptamana(zi) >= 5
              const Celula = onZi || onAlege ? 'button' : 'div'
              const eAleasa = !!onAlege && zi === ales
              return (
                <div key={zi} className={`relative min-h-28 border-l-2 border-line ${!inLuna(zi) ? 'bg-void/40' : weekend ? 'bg-canvas/60' : ''}`}>
                  <Celula
                    {...(onZi
                      ? { type: 'button' as const, onClick: () => onZi(zi), 'aria-label': `Eveniment nou, ${dataLunga(zi)}` }
                      : onAlege
                        ? { type: 'button' as const, onClick: () => onAlege(zi), 'aria-pressed': eAleasa, 'aria-label': `Alege ${dataLunga(zi)}` }
                        : {})}
                    className={`absolute inset-0 ${onZi || onAlege ? 'hover:bg-surface-2/70 focus-visible:bg-surface-2/70' : ''} ${
                      eAleasa ? 'bg-accent/10 outline outline-[3px] -outline-offset-[3px] outline-accent' : ''
                    }`}
                  />
                  <div className="pointer-events-none relative p-1.5">
                    <span
                      className={`inline-flex h-6 min-w-6 items-center justify-center px-1 font-mono text-sm ${
                        zi === azi_ ? 'pixel-frame-flat bg-accent text-void [--px-c:var(--color-accent-strong)]' : inLuna(zi) ? 'text-ink-muted' : 'text-ink-muted/45'
                      }`}
                    >
                      {Number(zi.slice(8))}
                    </span>
                    <ul className="mt-1 space-y-1">
                      {vizibile.map((b, i) =>
                        b ? (
                          <li key={b.e.id}>
                            <BaraEveniment e={b.e} zi={zi} bucata={b} onIndiciu={setIndiciu} onClick={() => deschide(b.e)} />
                          </li>
                        ) : (
                          <li key={`liber-${i}`} aria-hidden="true" className="h-5" />
                        ),
                      )}
                      {ascunse > 0 && (
                        <li>
                          <button
                            type="button"
                            onClick={() => setZiDeschisa(zi)}
                            className="pointer-events-auto px-1 text-xs text-accent hover:text-accent-strong"
                            aria-label={`Toate cele ${evs.length} evenimente din ${dataLunga(zi)}`}
                          >
                            +{ascunse} încă
                          </button>
                        </li>
                      )}
                    </ul>
                  </div>
                </div>
              )
              })
            })()}
          </div>
        ))}
      </div>

      {/* telefon: luna mică (toate zilele, cu puncte pentru evenimente) și ziua apăsată; dedesubt
          agenda lunii — în luna curentă, de azi încolo (zilele trecute, la cerere) */}
      <div className="space-y-3 md:hidden">
        <div className="pixel-frame bg-surface p-2">
          <div className="grid grid-cols-7">
            {ZILE_SCURT.map((z, i) => (
              <div key={z} className={`hud pb-1 text-center text-[0.65rem] ${i >= 5 ? 'text-accent' : 'text-ink-muted'}`}>
                {z}
              </div>
            ))}
            {zile.map((zi) => {
              const evs = dinZi(zi)
              const aleasa = zi === ziAleasaTel
              return (
                <button
                  key={zi}
                  type="button"
                  onClick={() => alegeTel(zi)}
                  aria-pressed={aleasa}
                  aria-label={`${dataLunga(zi)}${evs.length ? `, ${evs.length} ${evs.length === 1 ? 'eveniment' : 'evenimente'}` : ''}`}
                  className={`flex h-11 flex-col items-center justify-center gap-0.5 ${inLuna(zi) ? '' : 'opacity-40'} ${
                    aleasa ? 'bg-accent/15 outline outline-2 -outline-offset-2 outline-accent' : ''
                  }`}
                >
                  <span
                    className={`inline-flex h-6 min-w-6 items-center justify-center px-1 font-mono text-sm ${
                      zi === azi_ ? 'bg-accent text-void' : ziSaptamana(zi) >= 5 ? 'text-accent' : 'text-ink'
                    }`}
                  >
                    {Number(zi.slice(8))}
                  </span>
                  <span aria-hidden="true" className="flex h-1.5 gap-0.5">
                    {evs.slice(0, 3).map((e) => (
                      <span key={e.id} className="h-1.5 w-1.5" style={{ background: culoareEveniment(e) }} />
                    ))}
                  </span>
                </button>
              )
            })}
          </div>
        </div>
        {ziAleasaTel && (
          <section className="pixel-frame bg-surface p-3 [--px-c:var(--color-accent)]" aria-live="polite">
            <h3 className="hud mb-2 text-xs text-accent">
              {dataLunga(ziAleasaTel)}
              {ziAleasaTel === azi_ && ' · azi'}
            </h3>
            {dinZi(ziAleasaTel).length === 0 ? (
              <p className="text-sm text-ink-muted">Niciun eveniment.</p>
            ) : (
              <ul className="space-y-1.5">
                {dinZi(ziAleasaTel).map((e) => (
                  <li key={e.id}>
                    <BaraEveniment e={e} zi={ziAleasaTel} mare onClick={() => deschide(e)} />
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}
        <h3 className="hud pt-2 text-xs text-ink-muted">Evenimentele lunii</h3>
        {luna.luna === azi_.slice(0, 7) && !trecute && zile.some((zi) => inLuna(zi) && zi < azi_ && dinZi(zi).length > 0) && (
          <button type="button" onClick={() => setTrecute(true)} className="min-h-11 text-sm text-accent underline decoration-dotted underline-offset-4">
            Arată și zilele trecute ale lunii
          </button>
        )}
        {zile.filter((zi) => inLuna(zi) && (trecute || luna.luna !== azi_.slice(0, 7) || zi >= azi_) && dinZi(zi).length > 0).map((zi) => (
          <section key={zi} className="pixel-frame bg-surface p-3">
            <h3 className={`hud mb-2 text-xs ${zi === azi_ ? 'text-accent' : 'text-ink-muted'}`}>
              {dataLunga(zi)}
              {zi === azi_ && ' · azi'}
            </h3>
            <ul className="space-y-1.5">
              {dinZi(zi).map((e) => (
                <li key={e.id}>
                  <BaraEveniment e={e} zi={zi} mare onClick={() => deschide(e)} />
                </li>
              ))}
            </ul>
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

      <Fereastra
        titlu={detalii?.titlu ?? ''}
        banner={detalii?.banner}
        deschisa={detalii !== null}
        onInchide={() => {
          setDetalii(null)
          onInchis?.()
        }}
      >
        {detalii && (
          <DetaliiEveniment
            e={detalii}
            onModifica={
              onModifica &&
              (() => {
                setDetalii(null)
                onInchis?.()
                onModifica(detalii)
              })
            }
          />
        )}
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

function BaraEveniment({ e, zi, mare, bucata, onIndiciu, onClick }: {
  e: Eveniment
  zi: string
  mare?: boolean
  bucata?: Bucata
  onIndiciu?: OnIndiciu
  onClick: () => void
}) {
  const c = culoareEveniment(e)
  const ora = oraScurta(e, zi)
  if (bucata?.lung) return <Banda b={bucata} ora={ora} onIndiciu={onIndiciu} onClick={onClick} />
  const hover = onIndiciu && {
    onMouseEnter: (ev: React.MouseEvent<HTMLElement>) => arataDacaTaiat(ev.currentTarget, e, ora, onIndiciu),
    onFocus: (ev: React.FocusEvent<HTMLElement>) => arataDacaTaiat(ev.currentTarget, e, ora, onIndiciu),
    onMouseLeave: () => onIndiciu(null),
    onBlur: () => onIndiciu(null),
  }
  return (
    <button
      type="button"
      onClick={onClick}
      {...hover}
      title={onIndiciu ? undefined : `${e.titlu} · ${interval(e)}`}
      className={`pointer-events-auto flex w-full gap-1.5 bg-canvas text-left text-ink hover:bg-navy ${
        mare ? 'min-h-11 items-start gap-2.5 px-3 py-2 text-base' : 'h-5 items-center px-1.5 text-xs'
      }`}
    >
      {/* categoria: un pătrățel colorat (fără bare în lateral) */}
      <span aria-hidden="true" className={`shrink-0 ${mare ? 'mt-2 h-2.5 w-2.5' : 'h-2 w-2'}`} style={{ background: c }} />
      {ora && <span className="shrink-0 font-mono text-ink-muted">{ora}</span>}
      {mare ? (
        /* agenda de pe telefon: titlul întreg și, dedesubt, locul */
        <span className="min-w-0 flex-1">
          <span className="block break-words">{e.titlu}</span>
          {locScurt(e) && <span className="block truncate text-sm text-ink-muted">{locScurt(e)}</span>}
          {!e.public && (
            <span className="mt-1 block">
              <DepartamenteEveniment publicuri={e.publicuri} />
            </span>
          )}
        </span>
      ) : (
        <span data-titlu className="min-w-0 flex-1 truncate">{e.titlu}</span>
      )}
      {!e.public && !mare && <DepartamenteEveniment publicuri={e.publicuri} puncte />}
      {!e.public && (
        <span className="shrink-0 font-mono text-[0.65rem] text-ink-muted" title="Privat">
          ◆
        </span>
      )}
    </button>
  )
}

/* O bucată dintr-o bandă pe mai multe zile: nuanțată în culoarea categoriei și lipită de bucățile
   din zilele vecine (iese peste padding-ul celulei și peste linia dintre zile). Titlul stă doar în
   prima bucată din săptămână și se întinde peste toate zilele benzii. */
function Banda({ b, ora, onIndiciu, onClick }: { b: Bucata; ora: string | null; onIndiciu?: OnIndiciu; onClick: () => void }) {
  const c = culoareEveniment(b.e)
  return (
    <button
      type="button"
      onClick={onClick}
      title={onIndiciu ? undefined : `${b.e.titlu} · ${interval(b.e)}`}
      {...(onIndiciu && {
        onMouseEnter: (ev: React.MouseEvent<HTMLElement>) => arataDacaTaiat(ev.currentTarget, b.e, ora, onIndiciu, !b.inceput),
        onFocus: (ev: React.FocusEvent<HTMLElement>) => arataDacaTaiat(ev.currentTarget, b.e, ora, onIndiciu, !b.inceput),
        onMouseLeave: () => onIndiciu(null),
        onBlur: () => onIndiciu(null),
      })}
      aria-label={b.inceput ? undefined : `${b.e.titlu} (continuare)`}
      className={`pointer-events-auto relative flex h-5 items-center gap-1.5 text-left text-xs text-ink hover:brightness-125 ${
        b.stanga ? '-ml-2 pl-0' : 'pl-1.5'
      } ${b.dreapta ? '-mr-1.5 pr-0' : 'pr-1.5'}`}
      style={{
        width: `calc(100% + ${(b.stanga ? 8 : 0) + (b.dreapta ? 6 : 0)}px)`,
        background: `color-mix(in srgb, ${c} 24%, var(--color-canvas))`,
      }}
    >
      {b.inceput && (
        <>
          <span aria-hidden="true" className="h-2 w-2 shrink-0" style={{ background: c }} />
          {ora && <span className="relative z-10 shrink-0 font-mono text-ink-muted">{ora}</span>}
          <span
            data-titlu
            className="relative z-10 min-w-0 overflow-hidden text-ellipsis whitespace-nowrap"
            style={{ maxWidth: `calc(${b.zile} * 100% + ${(b.zile - 1) * 14}px)`, flex: '0 0 auto' }}
          >
            {b.e.titlu}
          </span>
        </>
      )}
      {!b.dreapta && !b.e.public && (
        <span className="ml-auto shrink-0 font-mono text-[0.65rem] text-ink-muted" title="Privat">
          ◆
        </span>
      )}
    </button>
  )
}

const LINK_EXTERN = 'text-accent underline decoration-dotted underline-offset-4 hover:text-accent-strong'
const BUTON_BAZA = 'pixel-frame pixel-press inline-flex min-h-11 items-center justify-center gap-2 px-3 text-center text-sm'
const BUTON = `${BUTON_BAZA} bg-surface-2 text-ink hover:text-accent hover:[--px-c:var(--color-accent)]`
const BUTON_PRIMAR = `${BUTON_BAZA} bg-accent font-semibold text-void [--px-c:var(--color-accent-strong)] hover:bg-accent-strong`

export function DetaliiEveniment({ e, actiuni, onModifica }: { e: Eveniment; actiuni?: ReactNode; onModifica?: () => void }) {
  const harta = linkHarta(e)
  const [copiat, setCopiat] = useState(false)
  const departamente = useDepartamente()
  const real = e.rezervare === null && !e.structura
  const copiaza = async () => {
    try {
      await navigator.clipboard.writeText(linkEveniment(e))
      setCopiat(true)
      window.setTimeout(() => setCopiat(false), 2000)
    } catch {
      window.prompt('Copiază linkul evenimentului:', linkEveniment(e))
    }
  }
  return (
    <div className="space-y-3 text-sm">
      {/* doar ce spune ceva: cine îl vede, dacă nu e pentru toată lumea */}
      {!e.public && (
        <p className="text-ink-muted">
          ◆ Doar pentru: <span className="text-ink">{rezumatPublicuri(e.publicuri, departamente) || 'anumite grupuri'}</span>
        </p>
      )}
      {!e.public && <DepartamenteEveniment publicuri={e.publicuri} />}
      <p className="text-ink">
        {interval(e)}
        {e.repeta_anual && <span className="text-ink-muted"> · în fiecare an</span>}
      </p>
      {(e.sala || e.loc || e.tip_loc === 'online') && (
        <p className="text-ink-muted">
          {e.tip_loc === 'online' ? 'Unde: ' : 'Loc: '}
          {e.sala ? (
            <a href={linkRuta('sala', e.sala.slug)} className={LINK_EXTERN}>
              {e.sala.nume}
            </a>
          ) : (
            <span className="text-ink">{locScurt(e)}</span>
          )}
          {harta && (
            <>
              {' · '}
              <a href={harta} target="_blank" rel="noopener noreferrer" className={LINK_EXTERN}>
                vezi pe hartă ↗
              </a>
            </>
          )}
        </p>
      )}
      {e.descriere && <p className="whitespace-pre-line text-ink">{e.descriere}</p>}
      {real && (
        /* acțiunile principale pe toată lățimea; dedesubt, două butoane egale */
        <div className="grid grid-cols-2 gap-3 pt-2">
          {e.link && (
            <a href={e.link} target="_blank" rel="noopener noreferrer" className={`${BUTON_PRIMAR} col-span-2`}>
              Mai multe detalii ↗
            </a>
          )}
          {e.tip_loc === 'online' && e.link_loc && (
            <a href={e.link_loc} target="_blank" rel="noopener noreferrer" className={`${BUTON} col-span-2`}>
              Intră online ↗
            </a>
          )}
          <a
            href={linkGoogleCalendar(e)}
            target="_blank"
            rel="noopener noreferrer"
            className={BUTON}
            aria-label="Adaugă în Google Calendar (se deschide într-o filă nouă)"
          >
            <CalendarIcon className="h-4 w-4 shrink-0" />
            În calendar ↗
          </a>
          <button type="button" onClick={() => void copiaza()} className={BUTON} aria-live="polite">
            <LinkIcon className="h-4 w-4 shrink-0" />
            {copiat ? 'Copiat ✓' : 'Copiază linkul'}
          </button>
          {onModifica && (
            /* pentru cine poate modifica evenimente (CDDD): sub celelalte, pe toată lățimea */
            <button type="button" onClick={onModifica} className={`${BUTON} col-span-2`}>
              Modifică evenimentul
            </button>
          )}
        </div>
      )}
      {actiuni}
    </div>
  )
}

function Legenda() {
  return (
    <LegendaExtensibila>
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
          <span className="font-mono text-[0.65rem] text-accent" aria-hidden>
            IMP
          </span>
          săptămână impară
        </span>
      </div>
    </LegendaExtensibila>
  )
}
