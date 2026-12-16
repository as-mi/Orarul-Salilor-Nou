import { useEffect, useId, useMemo, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from 'react'
import { useApi } from '../lib/http'
import { linkRuta, navigheaza } from '../lib/ruta'
import { Buton, Camp, INPUT, SeIncarca } from '../components/ui'
import { ChevronIcon } from '../components/icons'
import { dataRo } from '../admin/api'
import type { Optiuni, SaliLibere } from './api'

export type Tab = 'grupe' | 'sali' | 'fereastra' | 'profesori'

const TABURI: { id: Tab; titlu: string }[] = [
  { id: 'fereastra', titlu: 'Săli disponibile' },
  { id: 'grupe', titlu: 'Grupe' },
  { id: 'profesori', titlu: 'Profesori' },
  { id: 'sali', titlu: 'Săli' },
]

const NIVELURI = { licenta: 'Licență', master: 'Master' } as const

/* Căutarea de pe prima pagină: grupă, sală, săli libere într-o fereastră, profesor. */
// primul tab e și cel deschis implicit
export function Cautare({ tabInitial = 'fereastra' }: { tabInitial?: Tab }) {
  const [tab, setTab] = useState<Tab>(tabInitial)
  const { data, eroare } = useApi<Optiuni>('/api/orar/optiuni')
  const baza = useId()
  const butoane = useRef<(HTMLButtonElement | null)[]>([])

  useEffect(() => setTab(tabInitial), [tabInitial])

  // săgețile stânga/dreapta mută între taburi (modelul ARIA pentru tablist)
  const taste = (e: KeyboardEvent, i: number) => {
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!d) return
    e.preventDefault()
    const j = (i + d + TABURI.length) % TABURI.length
    setTab(TABURI[j].id)
    butoane.current[j]?.focus()
  }

  return (
    <div className="pixel-frame bg-surface">
      <div role="tablist" aria-label="Caută în orar" className="grid grid-cols-4 border-b-[3px] border-line">
        {TABURI.map((t, i) => {
          const activ = tab === t.id
          return (
            <button
              key={t.id}
              ref={(el) => {
                butoane.current[i] = el
              }}
              role="tab"
              id={`${baza}-tab-${t.id}`}
              aria-selected={activ}
              aria-controls={`${baza}-panou`}
              tabIndex={activ ? 0 : -1}
              onClick={() => setTab(t.id)}
              onKeyDown={(e) => taste(e, i)}
              className={`relative min-h-12 px-2 text-base ${activ ? 'bg-surface-2 text-accent' : 'text-ink-muted hover:text-ink'}`}
            >
              {t.titlu}
              {activ && <span aria-hidden="true" className="absolute inset-x-0 -bottom-[3px] h-[3px] bg-accent" />}
            </button>
          )
        })}
      </div>
      <div role="tabpanel" id={`${baza}-panou`} aria-labelledby={`${baza}-tab-${tab}`} className="p-4 md:p-5">
        {eroare ? (
          <p className="text-sm text-coral">{eroare}</p>
        ) : !data ? (
          <SeIncarca />
        ) : !data.perioada ? (
          <p className="text-sm text-ink-muted">Niciun orar publicat încă.</p>
        ) : (
          /* Toate panourile stau suprapuse în aceeași celulă: căsuța ia înălțimea celui mai
             înalt (Grupe), deci nu sare când schimbi tabul. Cele inactive sunt `invisible`,
             adică ascunse și pentru tastatură și cititoarele de ecran. Alegerile rămân. */
          <div className="grid">
            {(
              [
                ['grupe', <TabGrupe key="g" o={data} />],
                ['sali', <TabSali key="s" o={data} />],
                ['fereastra', <TabFereastra key="f" />],
                ['profesori', <TabProfesori key="p" o={data} />],
              ] as const
            ).map(([id, panou]) => (
              <div key={id} className={`[grid-area:1/1] ${tab === id ? '' : 'invisible'}`} aria-hidden={tab !== id}>
                {panou}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

/* Câmpurile stau într-o grilă cu coloane egale; rândul de acțiuni e lipit jos, ca
   butonul să fie în același loc pe toate taburile (căsuța are înălțimea celui mai înalt). */
const COLOANE = {
  1: '',
  2: 'sm:grid-cols-2',
  3: 'sm:grid-cols-3',
  4: 'sm:grid-cols-2 lg:grid-cols-4',
  5: 'sm:grid-cols-2 lg:grid-cols-5',
} as const

export function Formular({ onSubmit, children, buton, disabled, extra, coloane = 1 }: {
  onSubmit: () => void
  children: ReactNode
  buton: string
  disabled: boolean
  extra?: ReactNode
  coloane?: keyof typeof COLOANE
}) {
  const trimite = (e: FormEvent) => {
    e.preventDefault()
    if (!disabled) onSubmit()
  }
  return (
    <form onSubmit={trimite} className="flex h-full flex-col gap-4">
      <div className={`grid grid-cols-1 gap-3 ${COLOANE[coloane]}`}>{children}</div>
      <div className="mt-auto flex flex-col-reverse gap-3 border-t-[3px] border-line pt-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">{extra}</div>
        <Buton type="submit" varianta="primar" disabled={disabled} className="max-sm:w-full sm:min-w-48">
          {buton}
        </Buton>
      </div>
    </form>
  )
}

export function Select({ eticheta, valoare, onChange, gol, optiuni, disabled }: {
  eticheta: string
  valoare: string
  onChange: (v: string) => void
  gol: string
  optiuni: { v: string; t: string }[]
  disabled?: boolean
}) {
  return (
    <div className="min-w-0">
      <Camp eticheta={eticheta}>
        <select className={INPUT} value={valoare} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
          <option value="">{gol}</option>
          {optiuni.map((o) => (
            <option key={o.v} value={o.v}>
              {o.t}
            </option>
          ))}
        </select>
      </Camp>
    </div>
  )
}

const unice = <T,>(xs: T[]) => Array.from(new Set(xs))

/* Alegerea în cascadă Nivel → Domeniu → An → Grupă (aici și în „Orarul meu”). */
export function useAlegereGrupa(o: Optiuni) {
  const [nivel, setNivel] = useState('')
  const [domeniu, setDomeniu] = useState('')
  const [an, setAn] = useState('')
  const [grupa, setGrupa] = useState('')

  const dupaNivel = useMemo(() => o.grupe.filter((g) => !nivel || g.nivel === nivel), [o, nivel])
  const domenii = unice(dupaNivel.map((g) => g.domeniu ?? '')).filter(Boolean).sort()
  const dupaDomeniu = dupaNivel.filter((g) => !domeniu || g.domeniu === domeniu)
  const ani = unice(dupaDomeniu.map((g) => g.an ?? 0)).filter(Boolean).sort()
  const grupe = dupaDomeniu.filter((g) => !an || String(g.an) === an)
  const niveluri = unice(o.grupe.map((g) => g.nivel))

  // fiecare alegere o golește pe cele de după, dacă nu mai sunt valide
  useEffect(() => {
    if (domeniu && !domenii.includes(domeniu)) setDomeniu('')
  }, [domenii, domeniu])
  useEffect(() => {
    if (an && !ani.map(String).includes(an)) setAn('')
  }, [ani, an])
  useEffect(() => {
    if (grupa && !grupe.some((g) => g.slug === grupa)) setGrupa('')
  }, [grupe, grupa])

  return { o, nivel, setNivel, domeniu, setDomeniu, an, setAn, grupa, setGrupa, niveluri, domenii, ani, grupe }
}

export function CampuriGrupa({ a }: { a: ReturnType<typeof useAlegereGrupa> }) {
  return (
    <>
      <Select
        eticheta="Nivel"
        valoare={a.nivel}
        onChange={a.setNivel}
        gol="toate nivelurile"
        optiuni={a.niveluri.map((n) => ({ v: n, t: NIVELURI[n] }))}
      />
      <Select
        eticheta="Domeniu"
        valoare={a.domeniu}
        onChange={a.setDomeniu}
        gol="toate domeniile"
        optiuni={a.domenii.map((d) => ({ v: d, t: a.o.domenii[d] ?? d }))}
      />
      <Select eticheta="An" valoare={a.an} onChange={a.setAn} gol="toți anii" optiuni={a.ani.map((x) => ({ v: String(x), t: `Anul ${x}` }))} />
      <Select
        eticheta="Grupă"
        valoare={a.grupa}
        onChange={a.setGrupa}
        gol="alege grupa"
        optiuni={a.grupe.map((g) => ({ v: g.slug, t: g.nume }))}
      />
    </>
  )
}

function TabGrupe({ o }: { o: Optiuni }) {
  const a = useAlegereGrupa(o)
  const grupa = a.grupa
  return (
    <Formular
      buton="Vezi orarul"
      coloane={4}
      disabled={!grupa}
      onSubmit={() => navigheaza(linkRuta('grupa', grupa))}
      extra={
        <a href={linkRuta('grupe')} className="text-sm text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
          toate grupele, pe specializări →
        </a>
      }
    >
      <CampuriGrupa a={a} />
    </Formular>
  )
}

function TabSali({ o }: { o: Optiuni }) {
  const [sala, setSala] = useState('')
  return (
    <Formular
      buton="Vezi orarul sălii"
      disabled={!sala}
      onSubmit={() => navigheaza(linkRuta('sala', sala))}
      extra={
        <a href={linkRuta('sali')} className="text-sm text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
          toate sălile, cu gradul de ocupare →
        </a>
      }
    >
      <Select eticheta="Sală" valoare={sala} onChange={setSala} gol="alege sala" optiuni={o.sali.map((s) => ({ v: s.slug, t: s.nume }))} />
    </Formular>
  )
}

const pad = (n: number) => String(n).padStart(2, '0')

function TabFereastra() {
  const acum = new Date()
  const [data, setData] = useState(`${acum.getFullYear()}-${pad(acum.getMonth() + 1)}-${pad(acum.getDate())}`)
  const [de, setDe] = useState(`${pad(Math.min(acum.getHours(), 22))}:00`)
  const [pana, setPana] = useState(`${pad(Math.min(acum.getHours() + 1, 23))}:00`)
  const [cautare, setCautare] = useState<string | null>(null)
  const rez = useApi<SaliLibere>(cautare)
  const invalid = !data || !de || !pana || de >= pana
  /* Rezultatele iau locul formularului, în aceeași căsuță. Formularul rămâne dedesubt,
     invizibil, și dă în continuare înălțimea: tabul nu-și schimbă mărimea, iar lista lungă
     se derulează înăuntru. „Caută altă sală” readuce formularul cu valorile de dinainte. */
  return (
    <div className="relative h-full">
      <div className={`h-full ${cautare ? 'invisible' : ''}`} aria-hidden={!!cautare}>
        <Formular
          buton="Caută săli libere"
          coloane={3}
          disabled={invalid}
          onSubmit={() => setCautare(`/api/orar/sali-libere?${new URLSearchParams({ data, de_la: de, pana_la: pana })}`)}
        >
          <div className="min-w-0">
            <Camp eticheta="Data">
              <input type="date" className={INPUT} value={data} onChange={(e) => setData(e.target.value)} required />
            </Camp>
          </div>
          <div className="min-w-0">
            <Camp eticheta="De la">
              <input type="time" step={900} className={INPUT} value={de} onChange={(e) => setDe(e.target.value)} required />
            </Camp>
          </div>
          <div className="min-w-0">
            <Camp eticheta="Până la" ajutor={de && pana && de >= pana ? 'după ora de început' : undefined}>
              <input type="time" step={900} className={INPUT} value={pana} onChange={(e) => setPana(e.target.value)} required />
            </Camp>
          </div>
        </Formular>
      </div>
      {cautare && (
        <div className="absolute inset-0 flex flex-col gap-3">
          <RezultatLibere rez={rez.data} eroare={rez.eroare} />
          <div className="mt-auto flex flex-col-reverse gap-3 border-t-[3px] border-line pt-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="min-w-0 text-sm text-ink-muted">
              {dataRo(data)}, {de}–{pana}
            </p>
            <Buton varianta="primar" className="max-sm:w-full sm:min-w-48" onClick={() => setCautare(null)} autoFocus>
              Caută altă sală
            </Buton>
          </div>
        </div>
      )}
    </div>
  )
}

/* Sălile libere, de la cea mai mare la cea mai mică; fiecare duce la orarul ei. */
const INALTIME_SALA = 36 // px, h-9
const LATIME_MIN_SALA = 120 // px
const SPATIU = 8 // px, gap-2

/* Câte carduri de sală încap în spațiul dat (coloane × rânduri), măsurat la fiecare redimensionare. */
function useIncap() {
  // ref prin callback: containerul apare abia după ce sosesc rezultatele
  const [el, ref] = useState<HTMLDivElement | null>(null)
  const [loc, setLoc] = useState({ coloane: 2, randuri: 1 })
  useEffect(() => {
    if (!el) return
    const masoara = () => {
      const { width, height } = el.getBoundingClientRect()
      const coloane = Math.max(1, Math.floor((width + SPATIU) / (LATIME_MIN_SALA + SPATIU)))
      const randuri = Math.max(1, Math.floor((height + SPATIU) / (INALTIME_SALA + SPATIU)))
      setLoc((v) => (v.coloane === coloane && v.randuri === randuri ? v : { coloane, randuri }))
    }
    masoara()
    const ro = new ResizeObserver(masoara)
    ro.observe(el)
    return () => ro.disconnect()
  }, [el])
  return { ref, ...loc }
}

/* Sălile libere, de la cea mai mare la cea mai mică; fiecare duce la orarul ei. Câte încap în
   căsuță, pe pagini: săgețile din stânga și din dreapta arată sălile anterioare și următoare. */
function RezultatLibere({ rez, eroare }: { rez: SaliLibere | null; eroare: string | null }) {
  const { ref, coloane, randuri } = useIncap()
  const [pagina, setPagina] = useState(0)
  const sali = useMemo(
    () =>
      [...(rez?.libere ?? [])].sort(
        (a, b) => (b.nr_locuri ?? -1) - (a.nr_locuri ?? -1) || a.nume.localeCompare(b.nume, 'ro', { numeric: true }),
      ),
    [rez],
  )
  useEffect(() => setPagina(0), [rez])
  const pePagina = coloane * randuri
  const pagini = Math.max(1, Math.ceil(sali.length / pePagina))
  const p = Math.min(pagina, pagini - 1)

  if (eroare) return <p className="text-sm text-coral">{eroare}</p>
  if (!rez) return <SeIncarca />
  const sapt = rez.nedidactica
    ? `zi fără activitate didactică${rez.perioada_zilei ? ` (${rez.perioada_zilei})` : ''}`
    : rez.saptamana
      ? `săpt. ${rez.saptamana.numar}, ${rez.saptamana.paritate === 'SI' ? 'impară' : 'pară'}${rez.saptamana.exact ? '' : ' (aprox.)'}`
      : 'săptămână necunoscută'
  const sageata = (dir: -1 | 1) => (
    <button
      type="button"
      aria-label={dir < 0 ? 'Sălile anterioare' : 'Sălile următoare'}
      disabled={dir < 0 ? p === 0 : p >= pagini - 1}
      onClick={() => setPagina(p + dir)}
      className="flex w-9 shrink-0 items-center justify-center bg-surface-2 text-accent hover:text-gold disabled:text-line disabled:hover:text-line"
    >
      <ChevronIcon className={`h-4 w-4 ${dir < 0 ? 'rotate-180' : ''}`} />
    </button>
  )
  return (
    <div aria-live="polite" className="flex min-h-0 flex-1 flex-col gap-3">
      <p className="flex justify-between gap-3 text-sm text-ink-muted">
        <span
          className="min-w-0 truncate"
          title={rez.saptamana || rez.nedidactica ? undefined : 'Orele din două în două săptămâni sunt socotite ocupate.'}
        >
          <span className={sali.length ? 'text-grass' : 'text-gold'}>
            {sali.length === 0 ? 'Nicio sală liberă' : `${sali.length} ${sali.length === 1 ? 'sală liberă' : 'săli libere'}`}
          </span>{' '}
          · {sapt}
        </span>
        {pagini > 1 && (
          <span className="shrink-0 font-mono text-base leading-none">
            {p + 1}/{pagini}
          </span>
        )}
      </p>
      {sali.length > 0 && (
        <div className="flex min-h-0 flex-1 gap-2">
          {sageata(-1)}
          <div ref={ref} className="relative min-h-0 min-w-0 flex-1">
            <ul
              // rândurile împart toată înălțimea: cardurile au aceeași înălțime ca săgețile
              className="absolute inset-0 grid gap-2"
              style={{
                gridTemplateColumns: `repeat(${coloane}, minmax(0, 1fr))`,
                gridTemplateRows: `repeat(${randuri}, minmax(0, 1fr))`,
              }}
            >
              {sali.slice(p * pePagina, (p + 1) * pePagina).map((s) => (
                <li key={s.slug}>
                  <a
                    href={linkRuta('sala', s.slug)}
                    className="flex h-full items-center justify-between gap-2 bg-surface-2 px-3 hover:bg-canvas hover:text-accent"
                  >
                    <span className="truncate text-base text-ink">{s.nume}</span>
                    <span className="shrink-0 font-mono text-sm text-ink-muted">{s.nr_locuri ? `${s.nr_locuri} loc.` : '–'}</span>
                  </a>
                </li>
              ))}
            </ul>
          </div>
          {sageata(1)}
        </div>
      )}
    </div>
  )
}

function TabProfesori({ o }: { o: Optiuni }) {
  const [prof, setProf] = useState('')
  return (
    <Formular
      buton="Vezi orarul profesorului"
      disabled={!prof}
      onSubmit={() => navigheaza(linkRuta('profesor', prof))}
      extra={
        <a href={linkRuta('profesori')} className="text-sm text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
          toți profesorii, alfabetic →
        </a>
      }
    >
      <Select
        eticheta="Profesor"
        valoare={prof}
        onChange={setProf}
        gol="alege profesorul"
        optiuni={o.profesori.map((p) => ({ v: p.slug, t: p.nume }))}
      />
    </Formular>
  )
}
