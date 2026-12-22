import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ChevronIcon } from '../components/icons'
import { ZILE_AFISARE, type Activitate } from './api'

/* Personalizarea orarului unei grupe: pentru opționale, facultative și limbi străine (activitățile
   pachetelor), studentul alege ce vrea să vadă: o materie întreagă sau doar unele ore ale ei.
   Fiecare categorie are un buton care deschide/închide panoul ei, între butoane și orar. Alegerile se țin în localStorage, pe
   grupă; se salvează ce e ASCUNS, ca o activitate nouă dintr-un import să apară implicit.
   Excepție: tutoriatele specializării (toate seriile) sunt ASCUNSE implicit (sunt multe și opționale), deci la ele se
   salvează ce e ALES. În afară, ambele apar ca un singur set de chei ascunse.
   În „Orarul meu” alegerile stau pe cont (`cont`), nu în browser, și se poate scoate orice oră,
   nu doar din pachete; orele adăugate din alte grupe se scot ștergându-le, deci rămân vizibile. */

export type Categorie = 'optionale' | 'facultative' | 'limbi' | 'tutoriate'

export const CATEGORII: { id: Categorie; titlu: string }[] = [
  { id: 'optionale', titlu: 'Opționale' },
  { id: 'facultative', titlu: 'Facultative' },
  { id: 'limbi', titlu: 'Limbi străine' },
  { id: 'tutoriate', titlu: 'Tutoriate' },
]

const faraDiacritice = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

/* Categoria unei activități, după pachetul care o deține; null = nu e dintr-un pachet. */
export function categorie(a: Activitate): Categorie | null {
  if (a.pentru_tip === 'tutoriat') return 'tutoriate'
  if (a.pentru_tip !== 'optional') return null
  const p = faraDiacritice(a.pentru)
  if (p.includes('limbi')) return 'limbi'
  if (p.includes('facultativ')) return 'facultative'
  return 'optionale'
}

/* Cheie stabilă între importuri (ID-urile se schimbă la fiecare import). */
/* Secțiunea doar când există, ca alegerile salvate înainte de ea să rămână valabile. */
export const cheie = (a: Activitate) =>
  [a.materie, a.tip ?? '', a.zi, a.inceput, a.sfarsit, a.semigrupa ?? '', ...(a.sectiune ? [a.sectiune] : [])].join('|')

const CHEIE_STOCARE = (slug: string) => `orar:ascunse:${slug}`
const CHEIE_TUTORIATE = (slug: string) => `orar:tutoriate:${slug}`

function citeste(cheieStocare: string): Set<string> {
  try {
    const v = localStorage.getItem(cheieStocare)
    const lista = v ? JSON.parse(v) : []
    return new Set(Array.isArray(lista) ? lista.filter((x) => typeof x === 'string') : [])
  } catch {
    return new Set()
  }
}

function scrie(cheieStocare: string, chei: Set<string>) {
  try {
    if (chei.size) localStorage.setItem(cheieStocare, JSON.stringify([...chei]))
    else localStorage.removeItem(cheieStocare)
  } catch {
    /* fără stocare: alegerile țin doar cât e deschisă pagina */
  }
}

/* Alegerile ținute pe cont („Orarul meu”): ce e salvat acum și cum se salvează o alegere nouă. */
export type StocareCont = {
  ascunse: string[]
  tutoriateAlese: string[]
  salveaza: (ascunse: string[], tutoriateAlese: string[]) => void
}

const CHEIE_MUTAT = (slug: string) => `orar:pe-cont:${slug}`

export function usePersonalizare(slug: string, activitati: Activitate[], cont?: StocareCont) {
  const initial = (lista: string[] | undefined, cheieStocare: string) => (cont ? new Set(lista) : citeste(cheieStocare))
  const [ascunseSalvate, setAscunseSalvate] = useState<Set<string>>(() => initial(cont?.ascunse, CHEIE_STOCARE(slug)))
  const [tutoriateAlese, setTutoriateAlese] = useState<Set<string>>(() => initial(cont?.tutoriateAlese, CHEIE_TUTORIATE(slug)))
  const contAscunse = cont?.ascunse
  const contAlese = cont?.tutoriateAlese
  useEffect(() => {
    setAscunseSalvate(contAscunse ? new Set(contAscunse) : citeste(CHEIE_STOCARE(slug)))
    setTutoriateAlese(contAlese ? new Set(contAlese) : citeste(CHEIE_TUTORIATE(slug)))
  }, [slug, contAscunse, contAlese])

  // o singură dată: alegerile făcute înainte în browser pentru grupa contului trec pe cont
  const salveazaPeCont = cont?.salveaza
  const gol = !!cont && cont.ascunse.length === 0 && cont.tutoriateAlese.length === 0
  useEffect(() => {
    if (!salveazaPeCont) return
    try {
      if (localStorage.getItem(CHEIE_MUTAT(slug))) return
      localStorage.setItem(CHEIE_MUTAT(slug), '1')
    } catch {
      return
    }
    const vechi = citeste(CHEIE_STOCARE(slug))
    const alese = citeste(CHEIE_TUTORIATE(slug))
    if (gol && (vechi.size || alese.size)) salveazaPeCont([...vechi], [...alese])
  }, [slug, gol, salveazaPeCont])

  // tutoriatele ținute de cont nu se bifează: apar mereu
  const tutoriate = useMemo(
    () => new Set(activitati.filter((a) => categorie(a) === 'tutoriate' && !a.tinut).map(cheie)),
    [activitati],
  )
  // ce e ascuns acum: alegerile salvate + tutoriatele nebifate
  const ascunse = useMemo(() => {
    const n = new Set(ascunseSalvate)
    tutoriate.forEach((k) => tutoriateAlese.has(k) || n.add(k))
    return n
  }, [ascunseSalvate, tutoriate, tutoriateAlese])

  const setAscunse = useCallback(
    (nou: Set<string>) => {
      // tutoriatele alese care nu sunt în orarul de acum (alt semestru, reimport) rămân alese
      const alese = new Set([
        ...[...tutoriate].filter((k) => !nou.has(k)),
        ...[...tutoriateAlese].filter((k) => !tutoriate.has(k)),
      ])
      const restul = new Set([...nou].filter((k) => !tutoriate.has(k)))
      if (salveazaPeCont) salveazaPeCont([...restul], [...alese])
      else {
        scrie(CHEIE_STOCARE(slug), restul)
        scrie(CHEIE_TUTORIATE(slug), alese)
      }
      setAscunseSalvate(restul)
      setTutoriateAlese(alese)
    },
    [slug, tutoriate, tutoriateAlese, salveazaPeCont],
  )

  const peCont = !!cont
  const vizibila = useCallback(
    (a: Activitate) =>
      peCont ? !!a.adaugata || !!a.tinut || !ascunse.has(cheie(a)) : categorie(a) === null || !ascunse.has(cheie(a)),
    [ascunse, peCont],
  )

  // `ascunseSalvate` / `tutoriateAlese`: alegerile ca atare, pentru export (serverul aplică aceeași regulă)
  return { ascunse, setAscunse, vizibila, ascunseSalvate, tutoriateAlese }
}

const minute = (hm: string) => {
  const [h, m] = hm.split(':').map(Number)
  return h * 60 + m
}
const ORDINE_ZILE = Object.keys(ZILE_AFISARE)

/* categorie → materie → activitățile ei (cheile unice, în ordinea zilelor) */
function useGrupe(activitati: Activitate[]) {
  return useMemo(() => {
    const m = new Map<Categorie, Map<string, Activitate[]>>()
    const vazute = new Set<string>()
    for (const a of activitati) {
      const c = categorie(a)
      const k = cheie(a)
      if (!c || a.tinut || vazute.has(k)) continue
      vazute.add(k)
      if (!m.has(c)) m.set(c, new Map())
      const materii = m.get(c)!
      materii.set(a.materie, [...(materii.get(a.materie) ?? []), a])
    }
    for (const materii of m.values())
      for (const lista of materii.values())
        lista.sort((x, y) => ORDINE_ZILE.indexOf(x.zi) - ORDINE_ZILE.indexOf(y.zi) || minute(x.inceput) - minute(y.inceput))
    return m
  }, [activitati])
}

/* Rândul de butoane: câte unul pentru fiecare categorie prezentă în orar. Un click deschide
   panoul categoriei (`PanouPersonalizare`, sub rândul de butoane), încă un click îl închide. */
export function Personalizare({ activitati, ascunse, deschis, setDeschis }: {
  activitati: Activitate[]
  ascunse: Set<string>
  deschis: Categorie | null
  setDeschis: (c: Categorie | null) => void
}) {
  const grupe = useGrupe(activitati)
  if (grupe.size === 0) return null
  return (
    <div role="group" aria-label="Afișează" className="space-y-2">
      <span className="block text-xs text-ink-muted">Afișează</span>
      <div className="flex flex-wrap gap-2">
        {CATEGORII.filter((c) => grupe.has(c.id)).map((c) => {
          const materii = grupe.get(c.id)!
          const peMaterii = [...materii.values()].filter((l) => l.some((a) => !ascunse.has(cheie(a)))).length
          const activ = deschis === c.id
          return (
            <button
              key={c.id}
              type="button"
              aria-expanded={activ}
              aria-controls="panou-personalizare"
              onClick={() => setDeschis(activ ? null : c.id)}
              // toate butoanele închise arată la fel; ce e ales spune contorul, deschis = colorat
              className={`inline-flex min-h-11 items-center gap-2 px-3 text-sm ${
                activ ? 'bg-accent text-void' : 'bg-surface-2 text-ink hover:text-accent'
              }`}
            >
              {c.titlu}
              <span className={`font-mono text-base leading-none ${activ ? 'text-void' : 'text-accent'}`}>
                {peMaterii}/{materii.size}
              </span>
            </button>
          )
        })}
      </div>
    </div>
  )
}

/* Panoul categoriei deschise, între butoane și orar. Escape îl închide, ca și butonul. */
export function PanouPersonalizare({ activitati, culori, ascunse, setAscunse, slug, deschis, setDeschis }: {
  activitati: Activitate[]
  culori: Map<string, number>
  ascunse: Set<string>
  setAscunse: (s: Set<string>) => void
  slug: string
  deschis: Categorie | null
  setDeschis: (c: Categorie | null) => void
}) {
  const grupe = useGrupe(activitati)
  useEffect(() => {
    if (!deschis) return
    const tasta = (e: KeyboardEvent) => e.key === 'Escape' && setDeschis(null)
    document.addEventListener('keydown', tasta)
    return () => document.removeEventListener('keydown', tasta)
  }, [deschis, setDeschis])
  const materii = deschis ? grupe.get(deschis) : undefined
  if (!deschis || !materii) return null
  return (
    <Meniu
      key={deschis}
      titlu={CATEGORII.find((c) => c.id === deschis)!.titlu}
      materii={materii}
      culori={culori}
      ascunse={ascunse}
      slug={slug}
      onAplica={(nou) => {
        setAscunse(nou)
        setDeschis(null)
      }}
    />
  )
}

function Bifa({ stare, onChange, eticheta }: {
  stare: 'da' | 'nu' | 'partial'
  onChange: (v: boolean) => void
  eticheta: string
}) {
  const ref = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = stare === 'partial'
  }, [stare])
  return (
    <input
      ref={ref}
      type="checkbox"
      aria-label={eticheta}
      checked={stare === 'da'}
      onChange={(e) => onChange(e.target.checked)}
      className="h-5 w-5 shrink-0 cursor-pointer accent-[var(--color-accent)]"
    />
  )
}

/* Panoul unei categorii: în stânga materiile, într-o grilă fixă; săgeata unei materii îi
   deschide orele într-un submeniu (în dreapta pe ecran lat, dedesubt pe telefon), deci lista
   de materii nu se mută. Încă un click pe aceeași săgeată închide submeniul. */
function Meniu({ titlu, materii, culori, ascunse, slug, onAplica }: {
  titlu: string
  materii: Map<string, Activitate[]>
  culori: Map<string, number>
  ascunse: Set<string>
  slug: string
  onAplica: (s: Set<string>) => void
}) {
  // ciornă: se aplică doar la „Aplică”
  const [ciorna, setCiorna] = useState(() => new Set(ascunse))
  const [aleasa, setAleasa] = useState<string | null>(null)
  const nume = [...materii.keys()].sort((a, b) => a.localeCompare(b, 'ro'))
  const toate = [...materii.values()].flat()

  const stare = (lista: Activitate[]): 'da' | 'nu' | 'partial' => {
    const pornite = lista.filter((a) => !ciorna.has(cheie(a))).length
    return pornite === lista.length ? 'da' : pornite === 0 ? 'nu' : 'partial'
  }
  const seteaza = (lista: Activitate[], vizibile: boolean) =>
    setCiorna((v) => {
      const n = new Set(v)
      lista.forEach((a) => (vizibile ? n.delete(cheie(a)) : n.add(cheie(a))))
      return n
    })
  const ore = aleasa ? materii.get(aleasa) : undefined

  return (
    <section id="panou-personalizare" aria-label={`Alege ${titlu.toLowerCase()}`} className="pixel-frame flex flex-col bg-surface">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b-[3px] border-line px-4 py-3">
        <h2 className="hud text-accent">{titlu}</h2>
        <label className="flex cursor-pointer items-center gap-3">
          <Bifa stare={stare(toate)} onChange={(v) => seteaza(toate, v)} eticheta="Selectează tot" />
          <span className="text-sm font-semibold text-ink">Selectează tot</span>
        </label>
      </div>
      <div className={`grid min-h-0 ${ore ? 'lg:grid-cols-[minmax(0,1fr)_22rem]' : ''}`}>
        {/* coloanele după lățimea listei, nu a ecranului: cu submeniul deschis, lista e mai îngustă */}
        <div className="@container min-w-0">
          <ul className="grid max-h-[60vh] content-start gap-x-6 overflow-y-auto px-2 py-2 @lg:grid-cols-2 @4xl:grid-cols-3">
            {nume.map((m) => {
              const lista = materii.get(m)!
              const deschisa = aleasa === m
              const h = culori.get(m) ?? 0
              const pornite = lista.filter((a) => !ciorna.has(cheie(a))).length
              return (
                <li key={m} className={`flex items-center gap-3 px-2 ${deschisa ? 'bg-surface-2' : ''}`}>
                  <label className="flex min-h-11 min-w-0 flex-1 cursor-pointer items-center gap-3">
                    <Bifa stare={stare(lista)} onChange={(v) => seteaza(lista, v)} eticheta={m} />
                    <span aria-hidden="true" className="h-3 w-3 shrink-0" style={{ background: `hsl(${h} 80% 62%)` }} />
                    <span className="truncate text-ink" title={lista[0].denumire ?? undefined}>
                      {m}
                    </span>
                  </label>
                  <button
                    type="button"
                    aria-expanded={deschisa}
                    aria-controls="ore-materie"
                    aria-label={`${deschisa ? 'Ascunde' : 'Arată'} orele pentru ${m}`}
                    onClick={() => setAleasa(deschisa ? null : m)}
                    className={`flex min-h-9 shrink-0 items-center gap-1.5 px-2 font-mono text-base ${
                      deschisa ? 'bg-accent text-void' : 'bg-surface-2 text-ink-muted hover:text-ink'
                    }`}
                  >
                    {pornite}/{lista.length}
                    <ChevronIcon className="h-3 w-3" />
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
        {aleasa && ore && (
          <div
            id="ore-materie"
            className="flex max-h-[60vh] min-h-0 flex-col border-t-[3px] border-line lg:border-l-[3px] lg:border-t-0"
          >
            <div className="flex items-center gap-3 border-b-[3px] border-line px-4 py-2">
              <Bifa stare={stare(ore)} onChange={(v) => seteaza(ore, v)} eticheta={`Toate orele pentru ${aleasa}`} />
              <span className="min-w-0 flex-1 truncate font-semibold text-ink" title={ore[0].denumire ?? undefined}>
                {aleasa}
              </span>
              <button
                type="button"
                onClick={() => setAleasa(null)}
                aria-label="Închide orele"
                className="min-h-9 shrink-0 px-2 text-sm text-ink-muted hover:text-gold"
              >
                ✕
              </button>
            </div>
            <ul className="min-h-0 flex-1 overflow-y-auto px-4 py-2">
              {ore.map((a) => (
                <li key={cheie(a)}>
                  <label className="flex cursor-pointer items-start gap-3 py-1.5">
                    <span className="mt-0.5">
                      <Bifa
                        stare={ciorna.has(cheie(a)) ? 'nu' : 'da'}
                        onChange={(v) => seteaza([a], v)}
                        eticheta={`${a.tip ?? aleasa}, ${ZILE_AFISARE[a.zi]} ${a.inceput}`}
                      />
                    </span>
                    <span className="min-w-0 text-sm leading-tight">
                      <span className="block font-semibold text-ink">
                        {a.pentru_tip === 'tutoriat' ? a.pentru : a.tip ?? aleasa}
                        {a.semigrupa && <span className="ml-2 text-gold">{a.semigrupa.replace('_', ' ')}</span>}
                        {a.sectiune && <span className="ml-2 text-gold">{a.sectiune.replace('_', ' ')}</span>}
                        {a.frecventa && <span className="ml-2 text-gold">{a.frecventa === 'SI' ? 'impar' : 'par'}</span>}
                      </span>
                      <span className="block text-ink-muted">
                        {ZILE_AFISARE[a.zi]} {a.inceput}–{a.sfarsit}
                        {a.sala ? ` · ${a.sala}` : ''}
                      </span>
                      {a.profesor && <span className="block text-ink-muted">{a.profesor}</span>}
                    </span>
                  </label>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-3 border-t-[3px] border-line px-4 py-3">
        <button
          type="button"
          onClick={() => onAplica(ciorna)}
          className="pixel-frame pixel-press min-h-11 bg-accent px-5 text-sm font-semibold text-void [--px-c:var(--color-accent-strong)] hover:bg-gold"
        >
          Aplică
        </button>
        <span className="text-xs text-ink-muted">se ține minte în acest browser, pentru {slug.replace(/^grupa-/, 'grupa ')}</span>
      </div>
    </section>
  )
}
