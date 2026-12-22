import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent as RPointerEvent } from 'react'
import { CloseIcon, DatabaseIcon, GridIcon } from '../../components/icons'
import { useApi, type Coloana, type Randuri, type Schema, type Tabela } from '../api'
import { AdminPage, Buton, Insigna, LegendaExtensibila, Mesaj, SeIncarca } from '../ui'

/* Diagrama bazei de date, ca pe draw.io: tabele care se trag, legături pe cheile străine,
   mutare și zoom pe pânză. Click pe o tabelă → rândurile ei. */

const W = 264
const CAP = 34
const RAND = 24
const JOS = 8
const POZ_KEY = 'orar:schema:pozitii'

const GRUPURI: { cheie: string; titlu: string; culoare: string }[] = [
  { cheie: 'nomenclatoare', titlu: 'Nomenclatoare', culoare: 'var(--color-accent)' },
  { cheie: 'orar', titlu: 'Orar', culoare: 'var(--color-gold)' },
  { cheie: 'conturi', titlu: 'Conturi', culoare: 'var(--color-coral)' },
  { cheie: 'timp', titlu: 'Timp academic', culoare: 'var(--color-grass)' },
  { cheie: 'generator', titlu: 'Generator', culoare: 'var(--color-ink-muted)' },
  { cheie: 'calendar', titlu: 'Calendar', culoare: 'var(--color-accent-strong)' },
  { cheie: 'sesizari', titlu: 'Sesizări', culoare: 'var(--color-coral)' },
  { cheie: 'tutoriate', titlu: 'Tutoriate', culoare: 'var(--color-gold)' },
  { cheie: 'abonamente', titlu: 'Abonamente la calendar', culoare: 'var(--color-grass)' },
  { cheie: 'interfata', titlu: 'Interfață', culoare: 'var(--color-grass)' },
  { cheie: 'voluntari', titlu: 'Voluntari', culoare: 'var(--color-accent)' },
]
const culoare = (grup: string) => GRUPURI.find((g) => g.cheie === grup)?.culoare ?? 'var(--color-line)'

type Poz = Record<string, { x: number; y: number }>
type Vedere = { x: number; y: number; k: number }

const inaltime = (t: Tabela) => CAP + t.coloane.length * RAND + JOS
const limiteaza = (k: number) => Math.min(1.6, Math.max(0.25, k))

function aranjeaza(tabele: Tabela[]): Poz {
  const poz: Poz = {}
  GRUPURI.forEach((g, i) => {
    let y = 40
    for (const t of tabele.filter((t) => t.grup === g.cheie)) {
      poz[t.nume] = { x: 40 + i * (W + 140), y }
      y += inaltime(t) + 44
    }
  })
  tabele.forEach((t, i) => (poz[t.nume] ??= { x: 40 + GRUPURI.length * (W + 140), y: 40 + i * 60 }))
  return poz
}

function citestePoz(): Poz | null {
  try {
    const s = localStorage.getItem(POZ_KEY)
    return s ? (JSON.parse(s) as Poz) : null
  } catch {
    return null
  }
}

function salveazaPoz(p: Poz) {
  try {
    localStorage.setItem(POZ_KEY, JSON.stringify(p))
  } catch {
    /* fără stocare: pozițiile țin doar cât e deschisă pagina */
  }
}

export function SchemaView() {
  const { data, eroare } = useApi<Schema>('/api/admin/schema')
  const [mod, setMod] = useState<'diagrama' | 'lista'>(() =>
    typeof window !== 'undefined' && window.innerWidth < 768 ? 'lista' : 'diagrama',
  )
  const [deschisa, setDeschisa] = useState<string | null>(null)

  return (
    <AdminPage
      lat
      titlu="Schema bazei de date"
      descriere="Tabelele, coloanele și legăturile dintre ele, generate direct din modele. Trage tabelele ca să le rearanjezi, mută pânza cu mouse-ul, mărește cu rotița. Click pe o tabelă arată rândurile ei (doar citire)."
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <div role="group" aria-label="Mod de afișare" className="flex gap-2">
              <Buton
                aria-pressed={mod === 'diagrama'}
                varianta={mod === 'diagrama' ? 'primar' : 'secundar'}
                onClick={() => setMod('diagrama')}
              >
                <DatabaseIcon className="h-4 w-4" /> Diagramă
              </Buton>
              <Buton
                aria-pressed={mod === 'lista'}
                varianta={mod === 'lista' ? 'primar' : 'secundar'}
                onClick={() => setMod('lista')}
              >
                <GridIcon className="h-4 w-4" /> Listă
              </Buton>
            </div>
            <LegendaExtensibila>
              <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-muted" aria-label="Legendă">
                {GRUPURI.map((g) => (
                  <li key={g.cheie} className="flex items-center gap-1.5">
                    <span aria-hidden="true" className="h-3 w-3" style={{ background: g.culoare }} />
                    {g.titlu}
                  </li>
                ))}
              </ul>
            </LegendaExtensibila>
            <span className="ml-auto font-mono text-base text-ink-muted">
              {data.tabele.length} tabele · {data.dialect}
            </span>
          </div>
          {mod === 'diagrama' ? (
            <Diagrama tabele={data.tabele} onDeschide={setDeschisa} selectata={deschisa} />
          ) : (
            <Lista tabele={data.tabele} onDeschide={setDeschisa} />
          )}
        </>
      )}
      {deschisa && <PanouRanduri tabela={deschisa} onInchide={() => setDeschisa(null)} />}
    </AdminPage>
  )
}

// ── diagrama ──────────────────────────────────────────────────────────────

type Tragere =
  | { fel: 'pana'; px: number; py: number; ox: number; oy: number }
  | { fel: 'tabela'; nume: string; px: number; py: number; ox: number; oy: number; mutat: boolean }

function Diagrama({
  tabele,
  onDeschide,
  selectata,
}: {
  tabele: Tabela[]
  onDeschide: (t: string) => void
  selectata: string | null
}) {
  const panza = useRef<HTMLDivElement>(null)
  const [poz, setPoz] = useState<Poz>(() => ({ ...aranjeaza(tabele), ...(citestePoz() ?? {}) }))
  const [vedere, setVedere] = useState<Vedere>({ x: 0, y: 0, k: 0.8 })
  const [activa, setActiva] = useState<string | null>(null)
  const tragere = useRef<Tragere | null>(null)
  const dupaNume = useMemo(() => Object.fromEntries(tabele.map((t) => [t.nume, t])), [tabele])

  const potriveste = useCallback(
    (p: Poz = poz) => {
      const el = panza.current
      if (!el) return
      const lista = tabele.map((t) => ({ ...p[t.nume], h: inaltime(t) }))
      const minX = Math.min(...lista.map((b) => b.x))
      const minY = Math.min(...lista.map((b) => b.y))
      const maxX = Math.max(...lista.map((b) => b.x + W))
      const maxY = Math.max(...lista.map((b) => b.y + b.h))
      const k = limiteaza(Math.min(el.clientWidth / (maxX - minX + 60), el.clientHeight / (maxY - minY + 60)))
      setVedere({ k, x: (el.clientWidth - (maxX - minX) * k) / 2 - minX * k, y: 24 - minY * k })
    },
    [poz, tabele],
  )

  // potrivire o singură dată, la prima afișare
  const potrivitInitial = useRef(false)
  useEffect(() => {
    if (potrivitInitial.current) return
    potrivitInitial.current = true
    potriveste()
  }, [potriveste])

  // zoom cu rotița, în jurul cursorului (ascultător ne-pasiv, ca să oprim derularea paginii)
  useEffect(() => {
    const el = panza.current
    if (!el) return
    const roata = (e: WheelEvent) => {
      e.preventDefault()
      const r = el.getBoundingClientRect()
      const mx = e.clientX - r.left
      const my = e.clientY - r.top
      setVedere((v) => {
        const k = limiteaza(v.k * (e.deltaY < 0 ? 1.1 : 1 / 1.1))
        return { k, x: mx - (mx - v.x) * (k / v.k), y: my - (my - v.y) * (k / v.k) }
      })
    }
    el.addEventListener('wheel', roata, { passive: false })
    return () => el.removeEventListener('wheel', roata)
  }, [])

  const zoom = (f: number) => {
    const el = panza.current
    if (!el) return
    const mx = el.clientWidth / 2
    const my = el.clientHeight / 2
    setVedere((v) => {
      const k = limiteaza(v.k * f)
      return { k, x: mx - (mx - v.x) * (k / v.k), y: my - (my - v.y) * (k / v.k) }
    })
  }

  const jos = (e: RPointerEvent, nume?: string) => {
    if (e.button !== 0) return
    e.currentTarget.setPointerCapture(e.pointerId)
    e.stopPropagation()
    tragere.current = nume
      ? { fel: 'tabela', nume, px: e.clientX, py: e.clientY, ox: poz[nume].x, oy: poz[nume].y, mutat: false }
      : { fel: 'pana', px: e.clientX, py: e.clientY, ox: vedere.x, oy: vedere.y }
  }

  const misca = (e: RPointerEvent) => {
    const t = tragere.current
    if (!t) return
    const dx = e.clientX - t.px
    const dy = e.clientY - t.py
    if (t.fel === 'pana') {
      setVedere((v) => ({ ...v, x: t.ox + dx, y: t.oy + dy }))
      return
    }
    if (Math.abs(dx) + Math.abs(dy) > 4) t.mutat = true
    if (t.mutat) {
      const x = Math.round(t.ox + dx / vedere.k)
      const y = Math.round(t.oy + dy / vedere.k)
      setPoz((p) => ({ ...p, [t.nume]: { x, y } }))
    }
  }

  const sus = () => {
    const t = tragere.current
    tragere.current = null
    if (t?.fel !== 'tabela') return
    if (t.mutat) {
      setPoz((p) => {
        salveazaPoz(p)
        return p
      })
    } else {
      onDeschide(t.nume)
    }
  }

  const rearanjeaza = () => {
    const p = aranjeaza(tabele)
    setPoz(p)
    salveazaPoz(p)
    potriveste(p)
  }

  const evidentiata = activa ?? selectata
  const legaturi = tabele.flatMap((t) =>
    t.coloane.flatMap((c, i) =>
      c.fk.map((fk) => {
        const [tinta, col] = fk.split('.')
        const tt = dupaNume[tinta] as Tabela | undefined
        return { sursa: t, i, tinta: tt, j: tt ? Math.max(0, tt.coloane.findIndex((x) => x.nume === col)) : 0 }
      }),
    ),
  )

  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-2">
        <Buton onClick={() => zoom(1 / 1.2)} aria-label="Micșorează">
          −
        </Buton>
        <Buton onClick={() => zoom(1.2)} aria-label="Mărește">
          +
        </Buton>
        <Buton onClick={() => potriveste()}>Potrivește</Buton>
        <Buton onClick={rearanjeaza}>Aranjează din nou</Buton>
        <span className="self-center font-mono text-base text-ink-muted">{Math.round(vedere.k * 100)}%</span>
      </div>
      <div
        ref={panza}
        onPointerDown={(e) => jos(e)}
        onPointerMove={misca}
        onPointerUp={sus}
        onPointerCancel={sus}
        className="pixel-frame-flat relative h-[72vh] min-h-[460px] cursor-grab touch-none select-none overflow-hidden bg-canvas active:cursor-grabbing"
        style={{
          backgroundImage:
            "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24'%3E%3Crect width='2' height='2' fill='%233a4680'/%3E%3C/svg%3E\")",
          backgroundSize: `${24 * vedere.k}px ${24 * vedere.k}px`,
          backgroundPosition: `${vedere.x}px ${vedere.y}px`,
        }}
      >
        <div
          className="absolute left-0 top-0 origin-top-left"
          style={{ transform: `translate(${vedere.x}px, ${vedere.y}px) scale(${vedere.k})` }}
        >
          <svg className="pointer-events-none absolute left-0 top-0 overflow-visible" width="1" height="1" aria-hidden="true">
            {legaturi.map(({ sursa, i, tinta, j }) => {
              if (!tinta) return null
              const a = poz[sursa.nume]
              const b = poz[tinta.nume]
              const sy = a.y + CAP + i * RAND + RAND / 2
              const ty = b.y + CAP + j * RAND + RAND / 2
              let sx: number
              let tx: number
              let mx: number
              if (sursa === tinta) {
                sx = tx = a.x + W
                mx = sx + 30
              } else if (a.x + W + 40 <= b.x) {
                sx = a.x + W
                tx = b.x
                mx = (sx + tx) / 2
              } else if (b.x + W + 40 <= a.x) {
                sx = a.x
                tx = b.x + W
                mx = (sx + tx) / 2
              } else {
                sx = a.x + W
                tx = b.x + W
                mx = Math.max(sx, tx) + 32
              }
              const aprinsa = evidentiata === sursa.nume || evidentiata === tinta.nume
              const c = culoare(sursa.grup)
              return (
                <g key={`${sursa.nume}.${i}->${tinta.nume}`} opacity={evidentiata && !aprinsa ? 0.18 : aprinsa ? 1 : 0.6}>
                  <path
                    d={`M${sx} ${sy} H${mx} V${ty} H${tx}`}
                    fill="none"
                    stroke={c}
                    strokeWidth={aprinsa ? 4 : 3}
                    shapeRendering="crispEdges"
                  />
                  <rect x={sx - 4} y={sy - 4} width={8} height={8} fill="var(--color-canvas)" stroke={c} strokeWidth={2} />
                  <rect x={tx - 5} y={ty - 5} width={10} height={10} fill={c} />
                </g>
              )
            })}
          </svg>
          {tabele.map((t) => (
            <CutieTabela
              key={t.nume}
              t={t}
              x={poz[t.nume].x}
              y={poz[t.nume].y}
              aprinsa={evidentiata === t.nume}
              onJos={(e) => jos(e, t.nume)}
              onDeschide={() => onDeschide(t.nume)}
              onActiva={(v) => setActiva(v ? t.nume : null)}
            />
          ))}
        </div>
      </div>
      <p className="mt-2 text-xs text-ink-muted">
        Pătratul plin marchează tabela referită; cel gol, coloana care o referă. Pozițiile se păstrează în acest browser.
      </p>
    </div>
  )
}

function Marcaje({ c }: { c: Coloana }) {
  return (
    <span className="flex shrink-0 gap-1">
      {c.pk && <span className="text-gold">PK</span>}
      {c.fk.length > 0 && <span className="text-accent">FK</span>}
      {c.unic && !c.pk && <span className="text-grass">UQ</span>}
    </span>
  )
}

function CutieTabela({
  t,
  x,
  y,
  aprinsa,
  onJos,
  onDeschide,
  onActiva,
}: {
  t: Tabela
  x: number
  y: number
  aprinsa: boolean
  onJos: (e: RPointerEvent) => void
  onDeschide: () => void
  onActiva: (v: boolean) => void
}) {
  const c = culoare(t.grup)
  return (
    <div
      className="pixel-frame absolute bg-surface"
      style={{ left: x, top: y, width: W, ['--px-c' as string]: aprinsa ? 'var(--color-ink)' : c }}
      onPointerEnter={() => onActiva(true)}
      onPointerLeave={() => onActiva(false)}
    >
      <button
        type="button"
        onPointerDown={onJos}
        onClick={(e) => e.detail === 0 && onDeschide()}
        onFocus={() => onActiva(true)}
        onBlur={() => onActiva(false)}
        className="flex w-full cursor-move items-center justify-between gap-2 px-2.5 text-left text-void"
        style={{ height: CAP, background: c }}
        title="Trage ca să muți · click pentru rânduri"
      >
        <span className="hud truncate">{t.nume}</span>
        <span className="font-mono text-base leading-none">{t.randuri}</span>
      </button>
      <ul className="py-1" style={{ paddingBottom: JOS - 4 }}>
        {t.coloane.map((col) => (
          <li key={col.nume} className="flex items-center gap-2 px-2.5 font-mono text-base leading-none" style={{ height: RAND }}>
            <span className={`truncate ${col.pk ? 'text-gold' : 'text-ink'}`}>
              {col.nume}
              {col.nenul && !col.pk && <span className="text-ink-muted">*</span>}
            </span>
            <span className="ml-auto truncate text-ink-muted">{col.tip.toLowerCase()}</span>
            <Marcaje c={col} />
          </li>
        ))}
      </ul>
    </div>
  )
}

// ── lista (telefon, tastatură) ──────────────────────────────────────────

function Lista({ tabele, onDeschide }: { tabele: Tabela[]; onDeschide: (t: string) => void }) {
  return (
    <div className="space-y-8">
      {GRUPURI.map((g) => (
        <section key={g.cheie}>
          <h2 className="hud mb-3" style={{ color: g.culoare }}>
            {g.titlu}
          </h2>
          <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
            {tabele
              .filter((t) => t.grup === g.cheie)
              .map((t) => (
                <article key={t.nume} className="pixel-frame bg-surface" style={{ ['--px-c' as string]: g.culoare }}>
                  <div className="flex items-center justify-between gap-2 px-3 py-2" style={{ background: g.culoare }}>
                    <h3 className="hud truncate text-void">{t.nume}</h3>
                    <span className="font-mono text-base text-void">{t.randuri} rânduri</span>
                  </div>
                  <ul className="space-y-1 px-3 py-2">
                    {t.coloane.map((c) => (
                      <li key={c.nume} className="flex items-center gap-2 font-mono text-base leading-tight">
                        <span className={`min-w-0 truncate ${c.pk ? 'text-gold' : 'text-ink'}`}>
                          {c.nume}
                          {c.nenul && !c.pk && <span className="text-ink-muted">*</span>}
                        </span>
                        <span className="ml-auto shrink-0 text-ink-muted">{c.tip.toLowerCase()}</span>
                        <Marcaje c={c} />
                      </li>
                    ))}
                  </ul>
                  {t.coloane.some((c) => c.fk.length) && (
                    <p className="px-3 pb-2 text-xs text-ink-muted">
                      → {Array.from(new Set(t.coloane.flatMap((c) => c.fk.map((f) => f.split('.')[0])))).join(', ')}
                    </p>
                  )}
                  <div className="px-3 pb-3">
                    <Buton className="w-full" onClick={() => onDeschide(t.nume)}>
                      Vezi rândurile
                    </Buton>
                  </div>
                </article>
              ))}
          </div>
        </section>
      ))}
      <p className="text-xs text-ink-muted">* = NOT NULL · PK cheie primară · FK cheie străină · UQ unic</p>
    </div>
  )
}

// ── rândurile unei tabele ────────────────────────────────────────────────

const PE_PAGINA = 50

function PanouRanduri({ tabela, onInchide }: { tabela: string; onInchide: () => void }) {
  const [offset, setOffset] = useState(0)
  const { data, eroare, seIncarca } = useApi<Randuri>(
    `/api/admin/schema/${encodeURIComponent(tabela)}/randuri?limit=${PE_PAGINA}&offset=${offset}`,
  )
  const inchide = useRef<HTMLButtonElement>(null)

  useEffect(() => setOffset(0), [tabela])
  useEffect(() => {
    inchide.current?.focus()
    const tasta = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onInchide()
    }
    window.addEventListener('keydown', tasta)
    return () => window.removeEventListener('keydown', tasta)
  }, [tabela, onInchide])

  return (
    <>
      <div className="fixed inset-0 z-40 bg-void/70" aria-hidden="true" onClick={onInchide} />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={`Rândurile tabelei ${tabela}`}
        className="fixed inset-y-0 right-0 z-50 flex w-full max-w-4xl flex-col border-l-[3px] border-line bg-surface"
      >
        <div className="flex h-14 shrink-0 items-center gap-3 border-b-[3px] border-line px-4">
          <DatabaseIcon className="h-4 w-4 text-accent" />
          <h2 className="hud truncate text-ink">{tabela}</h2>
          {data && <Insigna>{data.total} rânduri</Insigna>}
          <button
            ref={inchide}
            type="button"
            onClick={onInchide}
            className="-mr-2 ml-auto flex h-11 w-11 items-center justify-center text-ink-muted hover:text-gold"
            aria-label="Închide"
          >
            <CloseIcon className="h-4 w-4" />
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-auto p-4">
          {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
          {!data ? (
            <SeIncarca />
          ) : data.total === 0 ? (
            <p className="text-sm text-ink-muted">Tabela e goală.</p>
          ) : (
            <table className="min-w-full text-left font-mono text-base">
              <thead className="sticky top-0 bg-surface">
                <tr>
                  {data.coloane.map((c) => (
                    <th
                      key={c}
                      className="whitespace-nowrap border-b-[3px] border-line py-1.5 pr-4 text-sm font-semibold text-accent"
                    >
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className={seIncarca ? 'opacity-50' : ''}>
                {data.randuri.map((r, i) => (
                  <tr key={i} className="border-b border-line/50 hover:bg-surface-2">
                    {r.map((v, j) => (
                      <td
                        key={j}
                        className="max-w-xs truncate whitespace-nowrap py-1 pr-4"
                        title={v === null ? 'NULL' : String(v)}
                      >
                        {v === null ? (
                          <span className="text-ink-muted/60">null</span>
                        ) : typeof v === 'boolean' ? (
                          <span className={v ? 'text-grass' : 'text-ink-muted'}>{String(v)}</span>
                        ) : (
                          <span className="text-ink">{String(v)}</span>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
        {data && data.total > PE_PAGINA && (
          <div className="flex shrink-0 items-center gap-3 border-t-[3px] border-line px-4 py-3">
            <Buton disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PE_PAGINA))}>
              ← Înapoi
            </Buton>
            <span className="font-mono text-base text-ink-muted">
              {offset + 1}–{Math.min(offset + PE_PAGINA, data.total)} din {data.total}
            </span>
            <Buton
              className="ml-auto"
              disabled={offset + PE_PAGINA >= data.total}
              onClick={() => setOffset(offset + PE_PAGINA)}
            >
              Înainte →
            </Buton>
          </div>
        )}
      </aside>
    </>
  )
}
