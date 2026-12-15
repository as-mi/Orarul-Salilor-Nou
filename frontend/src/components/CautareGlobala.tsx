import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import { useApi } from '../lib/http'
import { linkRuta, navigheaza } from '../lib/ruta'
import type { Optiuni } from '../orar/api'
import { AccountIcon, HomeIcon, PeopleIcon, RoomIcon, SearchIcon } from './icons'

/* Căutare în tot orarul (grupe, săli, profesori, pagini), din bara de sus.
   Datele vin din /api/orar/optiuni, încărcate la primul focus. Câmpul gol arată
   ultimele rezultate deschise. Scurtături: „/” sau Ctrl+K. */

type Tip = 'pagina' | 'grupa' | 'sala' | 'profesor'
type Rezultat = { tip: Tip; nume: string; href: string; detaliu?: string }

const ICON: Record<Tip, ReactNode> = {
  pagina: <HomeIcon className="h-4 w-4" />,
  grupa: <PeopleIcon className="h-4 w-4" />,
  sala: <RoomIcon className="h-4 w-4" />,
  profesor: <AccountIcon className="h-4 w-4" />,
}
const ETICHETA: Record<Tip, string> = { pagina: 'pagină', grupa: 'grupă', sala: 'sală', profesor: 'profesor' }

const PAGINI: Rezultat[] = [
  { tip: 'pagina', nume: 'Prima pagină', href: linkRuta('acasa') },
  { tip: 'pagina', nume: 'Toate grupele', href: linkRuta('grupe') },
  { tip: 'pagina', nume: 'Toate sălile · grad de ocupare', href: linkRuta('sali') },
  { tip: 'pagina', nume: 'Toți profesorii', href: linkRuta('profesori') },
  { tip: 'pagina', nume: 'Calendar ASMI', href: linkRuta('calendar') },
  { tip: 'pagina', nume: 'Săli libere într-un interval', href: linkRuta('acasa', null, { tab: 'fereastra' }) },
]

const MAX = 10
const CHEIE_RECENTE = 'orar:cautari-recente'
const fara = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

function citesteRecente(): Rezultat[] {
  try {
    const v = JSON.parse(localStorage.getItem(CHEIE_RECENTE) ?? '[]')
    return Array.isArray(v) ? v.slice(0, 5) : []
  } catch {
    return []
  }
}

function salveazaRecent(r: Rezultat) {
  try {
    const lista = [r, ...citesteRecente().filter((x) => x.href !== r.href)].slice(0, 5)
    localStorage.setItem(CHEIE_RECENTE, JSON.stringify(lista))
  } catch {
    /* fără localStorage: nu ținem minte */
  }
}

/* 0 = începe cu termenul, 1 = un cuvânt începe cu el, 2 = îl conține, -1 = nu se potrivește */
function scor(nume: string, q: string) {
  const n = fara(nume)
  if (n.startsWith(q)) return 0
  if (n.split(/[\s\-·()]+/).some((c) => c.startsWith(q))) return 1
  return n.includes(q) ? 2 : -1
}

export function CautareGlobala({ logat = false }: { logat?: boolean }) {
  const [deschis, setDeschis] = useState(false)
  const [text, setText] = useState('')
  const [activ, setActiv] = useState(0)
  const [cerut, setCerut] = useState(false)
  const [recente, setRecente] = useState<Rezultat[]>([])
  const { data, eroare } = useApi<Optiuni>(cerut ? '/api/orar/optiuni' : null)
  const input = useRef<HTMLInputElement>(null)
  const cutie = useRef<HTMLDivElement>(null)
  const idLista = useId()

  const toate = useMemo<Rezultat[]>(() => {
    const pagini = logat ? [{ tip: 'pagina' as const, nume: 'Orarul meu', href: linkRuta('orarul-meu') }, ...PAGINI] : PAGINI
    if (!data) return pagini
    return [
      ...pagini,
      ...data.grupe.map((g) => ({ tip: 'grupa' as const, nume: g.nume, href: linkRuta('grupa', g.slug), detaliu: data.domenii[g.domeniu ?? ''] ?? g.domeniu ?? undefined })),
      ...data.sali.map((s) => ({ tip: 'sala' as const, nume: s.nume, href: linkRuta('sala', s.slug), detaliu: s.tip })),
      ...data.profesori.map((p) => ({ tip: 'profesor' as const, nume: p.nume, href: linkRuta('profesor', p.slug) })),
    ]
  }, [data, logat])

  const q = fara(text.trim())
  const rezultate = useMemo(() => {
    if (!q) return recente
    return toate
      .map((r) => ({ r, s: Math.min(...[r.nume, r.detaliu ?? ''].map((t) => scor(t, q)).filter((x) => x >= 0), 9) }))
      .filter((x) => x.s < 9)
      .sort((a, b) => a.s - b.s || a.r.nume.localeCompare(b.r.nume, 'ro', { numeric: true }))
      .slice(0, MAX)
      .map((x) => x.r)
  }, [q, toate, recente])

  useEffect(() => setActiv(0), [q])

  // „/” sau Ctrl/Cmd+K mută focusul în căutare
  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      const scrie = t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName)
      if ((e.key === 'k' && (e.ctrlKey || e.metaKey)) || (e.key === '/' && !scrie)) {
        e.preventDefault()
        input.current?.focus()
      }
    }
    window.addEventListener('keydown', f)
    return () => window.removeEventListener('keydown', f)
  }, [])

  // click în afară închide lista
  useEffect(() => {
    if (!deschis) return
    const f = (e: MouseEvent) => !cutie.current?.contains(e.target as Node) && setDeschis(false)
    document.addEventListener('mousedown', f)
    return () => document.removeEventListener('mousedown', f)
  }, [deschis])

  const deschide = () => {
    setCerut(true)
    setRecente(citesteRecente())
    setDeschis(true)
  }

  const alege = (r: Rezultat) => {
    salveazaRecent(r)
    setText('')
    setDeschis(false)
    input.current?.blur()
    navigheaza(r.href)
  }

  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      if (text) setText('')
      else {
        setDeschis(false)
        input.current?.blur()
      }
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      if (!deschis) return deschide()
      const n = rezultate.length
      if (n) setActiv((a) => (a + (e.key === 'ArrowDown' ? 1 : n - 1)) % n)
    } else if (e.key === 'Enter' && rezultate[activ]) {
      e.preventDefault()
      alege(rezultate[activ])
    }
  }

  const arataLista = deschis && (q !== '' || recente.length > 0)

  return (
    <div ref={cutie} className="cautare-globala relative w-full max-w-xl">
      <label className="hud pixel-frame-flat flex min-h-9 items-center gap-2 bg-navy px-2 py-1 text-accent [--px-c:var(--color-accent)] focus-within:[--px-c:var(--color-accent-strong)]">
        <SearchIcon className="h-4 w-4 shrink-0" />
        <span className="sr-only">Caută în orar</span>
        <input
          ref={input}
          type="search"
          role="combobox"
          aria-expanded={arataLista}
          aria-controls={idLista}
          aria-autocomplete="list"
          aria-activedescendant={arataLista && rezultate[activ] ? `${idLista}-${activ}` : undefined}
          autoComplete="off"
          spellCheck={false}
          placeholder="caută grupă, sală, profesor…"
          value={text}
          onChange={(e) => {
            setText(e.target.value)
            if (!deschis) deschide()
          }}
          onFocus={deschide}
          onKeyDown={onKey}
          className="min-w-0 flex-1 bg-transparent text-accent placeholder:text-accent/60 focus:outline-none [&::-webkit-search-cancel-button]:hidden"
        />
        <kbd className="hidden font-mono text-xs text-accent/60 lg:block">/</kbd>
      </label>

      {arataLista && (
        <div className="pixel-frame absolute inset-x-0 top-full z-50 mt-2 max-h-[70vh] overflow-y-auto bg-surface [--px-c:var(--color-accent)]">
          {!q && <div className="hud px-3 pt-2 pb-1 text-xs text-ink-muted">căutări recente</div>}
          <ul id={idLista} role="listbox" aria-label="Rezultate">
            {rezultate.map((r, i) => (
              <li
                key={r.href}
                id={`${idLista}-${i}`}
                role="option"
                aria-selected={i === activ}
                onMouseEnter={() => setActiv(i)}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => alege(r)}
                className={`flex cursor-pointer items-center gap-3 px-3 py-2 ${i === activ ? 'bg-navy text-accent-strong' : 'text-ink'}`}
              >
                <span className="text-accent">{ICON[r.tip]}</span>
                <span className="min-w-0 flex-1 truncate text-base">{r.nume}</span>
                {r.detaliu && <span className="hidden truncate text-xs text-ink-muted sm:block">{r.detaliu}</span>}
                <span className="shrink-0 font-mono text-xs text-ink-muted">{ETICHETA[r.tip]}</span>
              </li>
            ))}
          </ul>
          {q && rezultate.length === 0 && (
            <p className="px-3 py-3 text-sm text-ink-muted">{eroare ? `Eroare: ${eroare}` : !data ? 'se încarcă…' : 'Niciun rezultat.'}</p>
          )}
        </div>
      )}
    </div>
  )
}
