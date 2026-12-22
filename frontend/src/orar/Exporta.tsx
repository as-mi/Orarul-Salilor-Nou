import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { ChevronIcon } from '../components/icons'
import { Buton } from '../components/ui'
import { api } from '../lib/http'
import type { Context } from './Grila'

/* „Exportă” pe orice orar (grupă, Orarul meu, profesor, sală), lângă „Raportează o problemă”:
   - PDF: fereastra de tipărire, cu doar orarul (`#orar-tiparit`, vezi `index.css`);
   - Adaugă în calendar: fișierul .ics, o copie fixă a semestrului, cu frecvența reală;
   - Abonare: un link pe care calendarul îl reîncarcă singur când se schimbă orarul.
   Pe orarul unei grupe, exportul ține cont de personalizare (ce e ascuns, ce tutoriate sunt alese).
   „Orarul meu” (`context = meu`) e personalizat pe cont: serverul îl citește de acolo, iar
   abonamentul lui urmează singur orice schimbare.
   Bifa „Pe toată ziua” (ținută în browser) pune fiecare oră în banda de sus a zilei, cu ora în
   titlu, pentru „Adaugă în calendar” și pentru „Abonare”. */

export type Abonament = { nume: string; url: string; webcal: string; google: string }
type Optiune = 'pdf' | 'calendar' | 'abonare'

/* Numele calendarului și al PDF-ului, ca `nume_calendar` din backend/app/public/export.py:
   „G141 · Orarul Sălilor ASMI”, „G141 Gr1 · …”, „Amf.501 · …”, „Orarul meu · …”. */
export function numeCalendar(context: Context | 'meu', titlu: string, semigrupa: string | null) {
  let baza = context === 'meu' ? 'Orarul meu' : context === 'grupa' && titlu.startsWith('Grupa ') ? `G${titlu.slice(6).replace(/ /g, '')}` : titlu
  if (context === 'grupa' && semigrupa) baza += ` ${semigrupa.replace(/_/g, '')}`
  return `${baza} · Orarul Sălilor ASMI`
}

const CHEIE_TOATA_ZIUA = 'orar:export:toata-ziua'

const OPTIUNI: { id: Optiune; titlu: string; detaliu: string }[] = [
  { id: 'pdf', titlu: 'PDF', detaliu: 'tipărește sau salvează orarul ca PDF' },
  { id: 'calendar', titlu: 'Adaugă în calendar', detaliu: 'fișier .ics pentru Google, Apple, Outlook' },
  { id: 'abonare', titlu: 'Abonare la calendar', detaliu: 'se actualizează singur când se schimbă orarul' },
]

export function Exporta({ context, slug, semigrupa, titlu, ascunse, tutoriateAlese }: {
  context: Context | 'meu'
  slug: string
  semigrupa: string | null
  titlu: string
  ascunse?: Set<string>
  tutoriateAlese?: Set<string>
}) {
  const [deschis, setDeschis] = useState(false)
  const [lucreaza, setLucreaza] = useState(false)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const [abonament, setAbonament] = useState<Abonament | null>(null)
  const [copiat, setCopiat] = useState(false)
  const [toataZiua, setToataZiua] = useState(() => {
    try {
      return localStorage.getItem(CHEIE_TOATA_ZIUA) === '1'
    } catch {
      return false
    }
  })
  const comutaToataZiua = () => {
    const nou = !toataZiua
    setToataZiua(nou)
    try {
      if (nou) localStorage.setItem(CHEIE_TOATA_ZIUA, '1')
      else localStorage.removeItem(CHEIE_TOATA_ZIUA)
    } catch {
      /* fără stocare: bifa ține cât e deschisă pagina */
    }
  }
  const cutie = useRef<HTMLDivElement>(null)
  const optiuni = useRef<(HTMLButtonElement | null)[]>([])

  // clic în afară sau Escape închid meniul și panoul abonamentului
  useEffect(() => {
    if (!deschis && !abonament) return
    const inchide = () => {
      setDeschis(false)
      setAbonament(null)
    }
    const afara = (e: MouseEvent) => {
      if (cutie.current && !cutie.current.contains(e.target as Node)) inchide()
    }
    const tasta = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape') inchide()
    }
    document.addEventListener('mousedown', afara)
    document.addEventListener('keydown', tasta)
    return () => {
      document.removeEventListener('mousedown', afara)
      document.removeEventListener('keydown', tasta)
    }
  }, [deschis, abonament])

  useEffect(() => {
    if (deschis) optiuni.current[0]?.focus()
  }, [deschis])

  const corp =
    context === 'meu'
      ? { context, toata_ziua: toataZiua }
      : {
          context,
          slug,
          semigrupa,
          ascunse: context === 'grupa' && ascunse ? [...ascunse] : [],
          tutoriate_alese: context === 'grupa' && tutoriateAlese ? [...tutoriateAlese] : [],
          toata_ziua: toataZiua,
        }

  const tipareste = () => {
    const vechi = document.title
    const html = document.documentElement
    const zona = document.getElementById('orar-tiparit')
    document.title = numeCalendar(context, titlu, semigrupa).replace(' · ', ' - ') // numele propus pentru PDF
    // Toată săptămâna pe o singură pagină: grila se micșorează cât să încapă pe înălțimea unei
    // pagini A4 culcate (210 mm − margini ≈ 730 px), cu loc pentru titlu.
    if (zona) {
      const inaltime = zona.offsetHeight + 70
      html.style.setProperty('--zoom-tiparire', String(Math.min(1, 720 / inaltime)))
    }
    html.classList.add('tipareste-orar')
    const gata = () => {
      document.title = vechi
      html.classList.remove('tipareste-orar')
      html.style.removeProperty('--zoom-tiparire')
    }
    window.addEventListener('afterprint', gata, { once: true })
    window.print()
  }

  const alege = async (o: Optiune) => {
    setDeschis(false)
    setMesaj(null)
    if (o === 'pdf') return tipareste()
    setLucreaza(true)
    try {
      if (o === 'calendar') {
        const nume = await api.descarca('/api/export/calendar', corp, 'Orar.ics')
        setMesaj({ ton: 'ok', text: `Am descărcat „${nume}”. Deschide-l ca să adaugi orarul în calendar.` })
      } else {
        setCopiat(false)
        setAbonament(await api.post<Abonament>('/api/export/abonamente', corp))
      }
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    } finally {
      setLucreaza(false)
    }
  }

  // săgețile sus/jos mută focalizarea între opțiuni
  const navigheaza = (e: KeyboardEvent, i: number) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
    e.preventDefault()
    const n = OPTIUNI.length + 1 // + bifa „Pe toată ziua”
    optiuni.current[(i + (e.key === 'ArrowDown' ? 1 : n - 1)) % n]?.focus()
  }

  const copiaza = (url: string) =>
    navigator.clipboard
      .writeText(url)
      .then(() => setCopiat(true))
      .catch(() => setMesaj({ ton: 'eroare', text: 'Nu am putut copia; selectează linkul din panou.' }))

  return (
    <div ref={cutie} className="flex flex-wrap items-center gap-3 sm:relative">
      <Buton
        className="max-sm:grow"
        onClick={() => {
          setAbonament(null)
          setDeschis((d) => !d)
        }}
        aria-haspopup="menu"
        aria-expanded={deschis}
        disabled={lucreaza}
      >
        {lucreaza ? 'Se pregătește…' : 'Exportă'}
        <ChevronIcon className={`h-3 w-3 ${deschis ? '-rotate-90' : 'rotate-90'}`} />
      </Buton>
      {mesaj && (
        <span role="status" className={`text-xs ${mesaj.ton === 'ok' ? 'text-grass' : 'text-coral'}`}>
          {mesaj.text}
        </span>
      )}

      {deschis && (
        <div role="menu" aria-label="Exportă orarul" className="pixel-frame absolute inset-x-0 top-full z-30 mt-2 bg-surface p-1 sm:right-auto sm:w-72">
          {OPTIUNI.map((o, i) => (
            <button
              key={o.id}
              ref={(el) => {
                optiuni.current[i] = el
              }}
              type="button"
              role="menuitem"
              onClick={() => alege(o.id)}
              onKeyDown={(e) => navigheaza(e, i)}
              className="block min-h-11 w-full px-3 py-2 text-left hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none"
            >
              <span className="block text-sm text-ink">{o.titlu}</span>
              <span className="block text-xs text-ink-muted">{o.detaliu}</span>
            </button>
          ))}
          <button
            ref={(el) => {
              optiuni.current[OPTIUNI.length] = el
            }}
            type="button"
            role="menuitemcheckbox"
            aria-checked={toataZiua}
            onClick={comutaToataZiua}
            onKeyDown={(e) => navigheaza(e, OPTIUNI.length)}
            className="mt-1 flex min-h-11 w-full items-start gap-3 border-t-2 border-line px-3 py-2 text-left hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none"
          >
            <span
              aria-hidden="true"
              className={`mt-0.5 grid h-4 w-4 shrink-0 place-items-center border-2 text-[10px] leading-none ${toataZiua ? 'border-accent bg-accent text-void' : 'border-line'}`}
            >
              {toataZiua ? '✓' : ''}
            </span>
            <span>
              <span className="block text-sm text-ink">Pe toată ziua</span>
              <span className="block text-xs text-ink-muted">în calendar, orele apar sus pe zi, cu ora în titlu</span>
            </span>
          </button>
        </div>
      )}

      {abonament && (
        <PanouAbonament
          abonament={abonament}
          copiat={copiat}
          onCopiaza={() => copiaza(abonament.url)}
          cand="când se schimbă orarul"
          nota={
            context === 'meu'
              ? 'Ce scoți sau adaugi în „Orarul meu” apare singur și în calendar.'
              : context === 'grupa'
                ? 'Dacă schimbi ce e ascuns în orar, abonează-te din nou.'
                : ''
          }
        />
      )}
    </div>
  )
}

/* Panoul de după „Abonare”: Google Calendar, Apple / Outlook (webcal), linkul de copiat. */
export function PanouAbonament({ abonament, copiat, onCopiaza, cand, nota, dreapta }: {
  abonament: Abonament
  copiat: boolean
  onCopiaza: () => void
  /* butonul e în dreapta rândului când încape (container query @2xl): panoul se deschide spre stânga */
  dreapta?: boolean
  /* când se actualizează: „când se schimbă orarul” */
  cand: string
  nota?: string
}) {
  return (
    <div
      role="dialog"
      aria-label="Abonare la calendar"
      className={`pixel-frame absolute left-0 top-full z-30 mt-2 w-[min(26rem,calc(100vw-2rem))] space-y-3 bg-surface p-4 ${dreapta ? '@2xl:left-auto @2xl:right-0' : ''}`}
    >
      <p className="text-sm text-ink">
        Abonează-te la <span className="text-gold">{abonament.nume}</span>: calendarul se actualizează singur {cand}.
      </p>
      <div className="flex flex-wrap gap-2">
        <a
          href={abonament.google}
          target="_blank"
          rel="noopener noreferrer"
          className="pixel-frame pixel-press inline-flex min-h-11 items-center bg-surface-2 px-3 text-sm text-ink hover:text-gold"
        >
          Google Calendar
        </a>
        <a
          href={abonament.webcal}
          className="pixel-frame pixel-press inline-flex min-h-11 items-center bg-surface-2 px-3 text-sm text-ink hover:text-gold"
        >
          Apple / Outlook
        </a>
        <Buton onClick={onCopiaza}>{copiat ? '✓ Copiat' : 'Copiază linkul'}</Buton>
      </div>
      <input
        readOnly
        value={abonament.url}
        onFocus={(e) => e.currentTarget.select()}
        aria-label="Linkul abonamentului"
        className="w-full bg-canvas px-2 py-1 font-mono text-xs text-ink-muted"
      />
      <p className="text-xs text-ink-muted">
        Google reîncarcă abonamentele o dată la câteva ore.{nota ? ` ${nota}` : ''} Ai un abonament mai vechi care apare cu
        linkul în loc de nume? Redenumește-l din setările calendarului sau abonează-te din nou.
      </p>
    </div>
  )
}
