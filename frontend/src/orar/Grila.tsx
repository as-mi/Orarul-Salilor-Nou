import { useState, type ReactNode } from 'react'
import { LegendaExtensibila } from '../components/ui'
import { linkRuta } from '../lib/ruta'
import { ZILE_AFISARE, type Activitate } from './api'

/* Grila săptămânală: zilele pe verticală, orele pe orizontală; activitățile care se suprapun
   (semigrupe, săptămâni alternante) stau pe benzi una sub alta. */

export type Context = 'grupa' | 'sala' | 'profesor'

/* desktop: orele împart lățimea în mod egal; o bandă (activități suprapuse în aceeași zi) = BANDA_PX */
const BANDA_PX = 104
const minute = (hm: string) => {
  const [h, m] = hm.split(':').map(Number)
  return h * 60 + m
}

/* Culoarea unei materii: nuanțe răspândite cu unghiul de aur, în ordinea alfabetică a
   materiilor din orarul afișat, ca două materii să nu semene între ele. */
export function culoriMaterii(activitati: Activitate[]): Map<string, number> {
  const materii = Array.from(new Set(activitati.map((a) => a.materie))).sort((a, b) => a.localeCompare(b, 'ro'))
  return new Map(materii.map((m, i) => [m, Math.round((i * 137.508 + 195) % 360)]))
}
const contur = (h: number) => `hsl(${h} 80% 62%)`
const fundal = (h: number) => `hsl(${h} 55% 45% / 0.22)`

/* Benzi: fiecare activitate a zilei primește prima bandă liberă (partiționare lacomă). */
function benzi(lista: Activitate[]) {
  const sortate = [...lista].sort((a, b) => minute(a.inceput) - minute(b.inceput) || minute(b.sfarsit) - minute(a.sfarsit))
  const sfarsitBanda: number[] = []
  const rez = sortate.map((a) => {
    let banda = sfarsitBanda.findIndex((f) => f <= minute(a.inceput))
    if (banda === -1) banda = sfarsitBanda.length
    sfarsitBanda[banda] = minute(a.sfarsit)
    return { a, banda }
  })
  return { rez, total: Math.max(1, sfarsitBanda.length) }
}

function Detalii({ a, context, faraLinkuri }: { a: Activitate; context: Context; faraLinkuri?: boolean }) {
  const link = 'hover:text-gold underline decoration-dotted underline-offset-2'
  // fără `profesori` (variantele din generator): doar textul „profesor”
  const profi = a.profesori?.length
    ? a.profesori
    : a.profesor
      ? [{ nume: a.profesor, slug: a.profesor_slug ?? '', saptamani: null }]
      : []
  // în orarul unui profesor, ceilalți profesori apar doar când sunt mai mulți
  const arataProfi = context === 'profesor' ? profi.length > 1 : profi.length > 0
  return (
    <>
      <div className="flex flex-wrap items-baseline gap-x-2">
        <span className="font-semibold text-ink" title={a.denumire ?? undefined}>
          {a.materie}
        </span>
        {a.tip && <span className="text-ink-muted">{a.tip}</span>}
      </div>
      <div className="text-ink-muted">
        {context !== 'sala' && a.sala && (
          a.sala_slug && !faraLinkuri ? <a className={link} href={linkRuta('sala', a.sala_slug)}>{a.sala}</a> : a.sala
        )}
        {context !== 'sala' && a.sala && arataProfi && ' · '}
        {arataProfi &&
          profi.map((p, i) => (
            <span key={p.slug || p.nume}>
              {i > 0 && ' / '}
              {faraLinkuri || !p.slug ? p.nume : <a className={link} href={linkRuta('profesor', p.slug)}>{p.nume}</a>}
              {p.saptamani && <span className="text-ink-muted"> ({p.saptamani})</span>}
            </span>
          ))}
      </div>
      {(context !== 'grupa' || a.pentru_tip === 'optional' || a.pentru_tip === 'tutoriat') && <div className="truncate text-ink-muted">{a.pentru}</div>}
    </>
  )
}

/* Primul rând al unei activități: intervalul orar în stânga, etichetele (par/impar,
   semigrupa, săptămânile) în dreapta sus. */
function Antet({ a, extra = [] }: { a: Activitate; extra?: string[] }) {
  return (
    <div className="flex items-start justify-between gap-2">
      <span className={`shrink-0 font-mono leading-none text-ink-muted text-sm`}>
        {a.inceput}–{a.sfarsit}
      </span>
      <span className="flex min-w-0 flex-wrap justify-end gap-1 overflow-hidden" style={{ maxHeight: '1.25rem' }}>
        {a.frecventa && <Eticheta>{a.frecventa === 'SI' ? 'impar' : 'par'}</Eticheta>}
        {a.semigrupa && <Eticheta>{a.semigrupa.replace('_', ' ')}</Eticheta>}
        {a.sectiune && <Eticheta>{a.sectiune.replace('_', ' ')}</Eticheta>}
        {a.saptamani && <Eticheta>{a.saptamani}</Eticheta>}
        {extra.map((e) => (
          <Eticheta key={e}>{e}</Eticheta>
        ))}
      </span>
    </div>
  )
}

function Eticheta({ children }: { children: string }) {
  return <span className="whitespace-nowrap px-1 leading-5 text-gold">{children}</span>
}

export function Grila({ activitati, context, estompeaza, culori: culoriDate, onSelect, selectat, etichete, actiune }: {
  activitati: Activitate[]
  /* culorile, calculate din tot orarul; altfel se calculează din `activitati` */
  culori?: Map<string, number>
  context: Context
  estompeaza: (a: Activitate) => boolean
  /* panoul de admin: activitățile se pot alege (fără linkuri spre paginile publice) */
  onSelect?: (a: Activitate) => void
  selectat?: number | null
  etichete?: (a: Activitate) => string[]
  /* „Orarul meu” în modul de personalizare: un buton în colțul fiecărei activități */
  actiune?: (a: Activitate) => ReactNode
}) {
  const zile = Object.keys(ZILE_AFISARE).filter((z, i) => i < 5 || activitati.some((a) => a.zi === z))
  const start = Math.min(8 * 60, ...activitati.map((a) => Math.floor(minute(a.inceput) / 60) * 60))
  const stop = Math.max(20 * 60, ...activitati.map((a) => Math.ceil(minute(a.sfarsit) / 60) * 60))
  const ore = Array.from({ length: (stop - start) / 60 }, (_, i) => start / 60 + i)
  const pct = (m: number) => ((m - start) / (stop - start)) * 100
  const culori = culoriDate ?? culoriMaterii(activitati)
  const stil = (a: Activitate) => {
    const h = culori.get(a.materie) ?? 0
    // orele adăugate din alte grupe („Orarul meu”) au chenarul punctat
    return { border: `2px ${a.adaugata ? 'dashed' : 'solid'} ${contur(h)}`, background: fundal(h) }
  }

  const [vedere, setVedere] = useVedere(onSelect ? 'grila' : 'lista')

  return (
    <>
      {/* telefon: lista pe zile (implicit) sau grila; la tipărire, mereu grila */}
      <div className="space-y-3 p-3 md:hidden print:hidden">
        <div role="group" aria-label="Cum arată orarul" className="flex gap-1 text-sm">
          {(
            [
              ['lista', 'Listă pe zile'],
              ['grila', 'Grilă'],
            ] as const
          ).map(([v, t]) => (
            <button
              key={v}
              type="button"
              aria-pressed={vedere === v}
              onClick={() => setVedere(v)}
              className={`min-h-10 flex-1 px-3 ${vedere === v ? 'pixel-frame-flat bg-accent text-void [--px-c:var(--color-accent-strong)]' : 'bg-surface-2 text-ink-muted'}`}
            >
              {t}
            </button>
          ))}
        </div>
        {vedere === 'lista' && (
          <ListaZile
            activitati={activitati}
            zile={zile}
            context={context}
            estompeaza={estompeaza}
            stil={stil}
            onSelect={onSelect}
            selectat={selectat}
            etichete={etichete}
            actiune={actiune}
          />
        )}
      </div>

      {/* zilele pe verticală, orele pe orizontală; pe ecrane înguste tabelul se derulează
          stânga–dreapta, iar coloana zilelor rămâne fixă */}
      <div className={`overflow-x-auto overscroll-x-contain ${vedere === 'lista' ? 'hidden md:block print:block' : ''}`}>
        <div
          className="grid [--zi:4.5rem] md:[--zi:5.5rem]"
          style={{ gridTemplateColumns: 'var(--zi) minmax(0, 1fr)', minWidth: 960 }}
        >
          <div className="sticky left-0 z-10 border-b-[3px] border-r-[3px] border-line bg-surface" />
          <div className="relative h-11 border-b-[3px] border-line">
            {ore.map((h, i) => (
              <div key={h} className="absolute bottom-2 font-mono text-base leading-none text-ink-muted" style={{ left: `calc(${pct((ore[0] + i) * 60)}% + 4px)` }}>
                {h}:00
              </div>
            ))}
          </div>
          {zile.map((z, iz) => {
            const { rez, total } = benzi(activitati.filter((a) => a.zi === z))
            const inaltime = total * BANDA_PX
            return (
              <div key={z} className="contents">
                {/* zilele alternează fundalul și sunt despărțite de o linie groasă, ca să se vadă
                    unde se termină o zi când are mai multe benzi */}
                <div
                  className={`hud sticky left-0 z-10 flex items-center border-r-[3px] border-line pl-3 pr-2 text-accent ${
                    iz > 0 ? 'border-t-[3px]' : ''
                  } ${iz % 2 ? 'bg-surface-2' : 'bg-surface'}`}
                >
                  {ZILE_AFISARE[z]}
                </div>
                <div
                  className={`relative ${iz > 0 ? 'border-t-[3px] border-line' : ''} ${iz % 2 ? 'bg-surface-2' : ''}`}
                  style={{ height: inaltime }}
                >
                  {ore.map((h, i) => (
                    <div key={h} aria-hidden="true" className="absolute inset-y-0 border-l border-dashed border-line/50" style={{ left: `${pct((ore[0] + i) * 60)}%` }} />
                  ))}
                  {rez.map(({ a, banda }) => (
                    <div
                      key={a.id}
                      role={onSelect ? 'button' : undefined}
                      tabIndex={onSelect ? 0 : undefined}
                      aria-pressed={onSelect ? selectat === a.id : undefined}
                      onClick={onSelect ? () => onSelect(a) : undefined}
                      onKeyDown={
                        onSelect
                          ? (e) => {
                              if (e.key === 'Enter' || e.key === ' ') {
                                e.preventDefault()
                                onSelect(a)
                              }
                            }
                          : undefined
                      }
                      className={`absolute overflow-hidden px-1.5 py-1 text-xs leading-tight [&>div]:truncate ${estompeaza(a) ? 'opacity-30' : ''} ${
                        onSelect ? 'cursor-pointer hover:brightness-125 focus-visible:outline-2 focus-visible:outline-gold' : ''
                      } ${selectat === a.id ? 'outline-2 outline-offset-1 outline-gold' : ''}`}
                      style={{
                        left: `calc(${pct(minute(a.inceput))}% + 2px)`,
                        width: `calc(${pct(minute(a.sfarsit)) - pct(minute(a.inceput))}% - 4px)`,
                        top: banda * BANDA_PX + 3,
                        height: BANDA_PX - 6,
                        ...stil(a),
                      }}
                      title={`${a.inceput}–${a.sfarsit} ${a.materie}${a.tip ? ` (${a.tip})` : ''}`}
                    >
                      <Antet a={a} extra={etichete?.(a)} />
                      <Detalii a={a} context={context} faraLinkuri={!!onSelect} />
                      {actiune && <div className="absolute right-0.5 top-0.5 !overflow-visible">{actiune(a)}</div>}
                    </div>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      </div>

    </>
  )
}

const CHEIE_VEDERE = 'orar:vedere-telefon'
type Vedere = 'lista' | 'grila'

/* Lista sau grila pe telefon, ținută în browser. */
function useVedere(implicita: Vedere): [Vedere, (v: Vedere) => void] {
  const [v, setV] = useState<Vedere>(() => {
    try {
      const salvata = localStorage.getItem(CHEIE_VEDERE)
      return salvata === 'lista' || salvata === 'grila' ? salvata : implicita
    } catch {
      return implicita
    }
  })
  return [
    v,
    (nou) => {
      setV(nou)
      try {
        localStorage.setItem(CHEIE_VEDERE, nou)
      } catch {
        /* fără stocare: alegerea ține cât e deschisă pagina */
      }
    },
  ]
}

const ZI_JS = ['Duminica', 'Luni', 'Marti', 'Miercuri', 'Joi', 'Vineri', 'Sambata']

/* Telefon: orarul pe zile, câte un card pe oră, în ordinea orelor. Sus, zilele: implicit azi
   (dacă are ore), altfel toată săptămâna. */
function ListaZile({ activitati, zile, context, estompeaza, stil, onSelect, selectat, etichete, actiune }: {
  activitati: Activitate[]
  zile: string[]
  context: Context
  estompeaza: (a: Activitate) => boolean
  stil: (a: Activitate) => { border: string; background: string }
  onSelect?: (a: Activitate) => void
  selectat?: number | null
  etichete?: (a: Activitate) => string[]
  actiune?: (a: Activitate) => ReactNode
}) {
  const cuOre = zile.filter((z) => activitati.some((a) => a.zi === z))
  const azi = ZI_JS[new Date().getDay()]
  const [zi, setZi] = useState<string | null>(() => (cuOre.includes(azi) ? azi : null))
  const ziAleasa = zi && cuOre.includes(zi) ? zi : null
  const afisate = ziAleasa ? [ziAleasa] : cuOre
  const chip = (on: boolean) =>
    `min-h-10 shrink-0 px-3 text-sm ${on ? 'pixel-frame-flat bg-surface-2 text-ink [--px-c:var(--color-accent)]' : 'text-ink-muted'}`

  if (cuOre.length === 0) return <p className="text-sm text-ink-muted">Nicio oră de afișat.</p>
  return (
    <div className="space-y-3">
      <div role="group" aria-label="Ziua" className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-1">
        <button type="button" aria-pressed={ziAleasa === null} onClick={() => setZi(null)} className={chip(ziAleasa === null)}>
          Toate
        </button>
        {cuOre.map((z) => (
          <button key={z} type="button" aria-pressed={ziAleasa === z} onClick={() => setZi(z)} className={chip(ziAleasa === z)}>
            {ZILE_AFISARE[z].slice(0, 2)}
            {z === azi && <span className="ml-1 text-xs text-accent">azi</span>}
          </button>
        ))}
      </div>
      {afisate.map((z) => {
        const ale = activitati
          .filter((a) => a.zi === z)
          .sort((a, b) => minute(a.inceput) - minute(b.inceput) || minute(a.sfarsit) - minute(b.sfarsit))
        return (
          <section key={z} aria-label={ZILE_AFISARE[z]} className="space-y-2">
            <h3 className="hud text-xs text-accent">
              {ZILE_AFISARE[z]}
              {z === azi && <span className="text-ink-muted"> · azi</span>}
            </h3>
            <ul className="space-y-2">
              {ale.map((a) => {
                const etich = [
                  a.frecventa ? (a.frecventa === 'SI' ? 'impar' : 'par') : null,
                  a.semigrupa?.replace('_', ' '),
                  a.sectiune?.replace('_', ' '),
                  a.saptamani,
                  ...(etichete?.(a) ?? []),
                ].filter(Boolean) as string[]
                const Corp = onSelect ? 'button' : 'div'
                return (
                  <li key={a.id} className={`relative ${estompeaza(a) ? 'opacity-40' : ''}`}>
                    <Corp
                      {...(onSelect ? { type: 'button' as const, onClick: () => onSelect(a), 'aria-pressed': selectat === a.id } : {})}
                      className={`flex w-full gap-3 px-3 py-2.5 text-left text-sm leading-snug ${selectat === a.id ? 'outline-2 outline-offset-1 outline-gold' : ''}`}
                      style={stil(a)}
                    >
                      <span className="w-12 shrink-0 font-mono text-ink">
                        {a.inceput}
                        <span className="block text-ink-muted">{a.sfarsit}</span>
                      </span>
                      <span className={`min-w-0 flex-1 space-y-0.5 ${actiune ? 'pr-8' : ''}`}>
                        <Detalii a={a} context={context} faraLinkuri={!!onSelect} />
                        {etich.length > 0 && (
                          <span className="flex flex-wrap gap-x-2 text-xs text-gold">
                            {etich.map((e) => (
                              <span key={e}>{e}</span>
                            ))}
                          </span>
                        )}
                      </span>
                    </Corp>
                    {actiune && <div className="absolute right-1 top-1">{actiune(a)}</div>}
                  </li>
                )
              })}
            </ul>
          </section>
        )
      })}
    </div>
  )
}

/* Legenda: materiile din orar, cu culoarea lor. */
export function LegendaMaterii({ activitati, culori: culoriDate, children }: {
  activitati: Activitate[]
  culori?: Map<string, number>
  /* explicații în plus, afișate sub materii, tot în legendă */
  children?: ReactNode
}) {
  const toate = culoriDate ?? culoriMaterii(activitati)
  const prezente = new Set(activitati.map((a) => a.materie))
  const culori = new Map([...toate].filter(([m]) => prezente.has(m)))
  const denumiri = new Map(activitati.map((a) => [a.materie, a.denumire]))
  return (
    <LegendaExtensibila titlu={`Legendă · ${culori.size} ${culori.size === 1 ? 'materie' : 'materii'}`}>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-muted" aria-label="Materii">
        {Array.from(culori).map(([m, h]) => (
          <li key={m} className="flex items-center gap-1.5" title={denumiri.get(m) ?? undefined}>
            <span aria-hidden="true" className="h-3 w-3" style={{ background: contur(h) }} />
            {m}
          </li>
        ))}
      </ul>
      {children}
    </LegendaExtensibila>
  )
}
