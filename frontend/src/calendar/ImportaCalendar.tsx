import { useEffect, useRef, useState } from 'react'
import { UploadIcon } from '../components/icons'
import { Buton } from '../components/ui'
import { api } from '../lib/http'
import { CATEGORII, type Categorie } from './api'

/* „Importă” pe Calendarul ASMI (permisiunea `evenimente`): o iconiță lângă „+ Adaugă eveniment”,
   care deschide un meniu cu modelul CSV și alegerea fișierului (.csv sau .ics). Întâi se vede ce
   s-ar adăuga (și ce rânduri au greșeli), apoi „Importă N” le adaugă. Evenimentele care există
   deja (același titlu, aceeași oră) sunt sărite.
   Meniul se ancorează de rândul butoanelor (părintele cu `relative`): pe telefon e cât rândul,
   pe ecranele late stă în dreapta, cu lățime fixă. */

type EvenimentCitit = {
  rand: number
  titlu: string
  inceput: string
  sfarsit: string
  toata_ziua: boolean
  fara_sfarsit: boolean
  categorie: Categorie
  loc: string | null
  avertismente: string[]
  exista: boolean
}
type Raspuns = {
  evenimente: EvenimentCitit[]
  erori: { rand: number; mesaj: string }[]
  noi: number
  existente: number
  adaugate: number
}

const URL_IMPORT = '/api/admin/calendar/import'

const cand = (e: EvenimentCitit) => {
  const zi = new Date(`${e.inceput.slice(0, 10)}T12:00`).toLocaleDateString('ro-RO', { day: 'numeric', month: 'short', year: 'numeric' })
  return e.toata_ziua ? zi : `${zi}, ${e.inceput.slice(11, 16)}`
}

const evenimente = (n: number) => (n === 1 ? 'un eveniment' : n < 20 ? `${n} evenimente` : `${n} de evenimente`)

export function ImportaCalendar({ onImportat }: { onImportat: () => void }) {
  const [deschis, setDeschis] = useState(false)
  const [fisier, setFisier] = useState<File | null>(null)
  const [citit, setCitit] = useState<Raspuns | null>(null)
  const [lucreaza, setLucreaza] = useState(false)
  const [eroare, setEroare] = useState<string | null>(null)
  const [gata, setGata] = useState<string | null>(null)
  const cutie = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)

  const reseteaza = () => {
    setFisier(null)
    setCitit(null)
    setEroare(null)
    if (input.current) input.current.value = ''
  }

  // clic în afară sau Escape închid meniul (nu cât se trimite ceva)
  useEffect(() => {
    if (!deschis) return
    const afara = (e: MouseEvent) => {
      if (!lucreaza && cutie.current && !cutie.current.contains(e.target as Node)) setDeschis(false)
    }
    const tasta = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !lucreaza) setDeschis(false)
    }
    document.addEventListener('mousedown', afara)
    document.addEventListener('keydown', tasta)
    return () => {
      document.removeEventListener('mousedown', afara)
      document.removeEventListener('keydown', tasta)
    }
  }, [deschis, lucreaza])

  async function trimite(f: File, aplica: boolean) {
    setLucreaza(true)
    setEroare(null)
    try {
      const d = new FormData()
      d.append('fisier', f)
      d.append('aplica', aplica ? 'true' : 'false')
      const r = await api.form<Raspuns>(URL_IMPORT, d)
      if (aplica) {
        setGata(r.adaugate ? `Am adăugat ${evenimente(r.adaugate)} în calendar.` : 'Nu era nimic nou de adăugat.')
        reseteaza()
        onImportat()
      } else {
        setCitit(r)
      }
    } catch (e) {
      setEroare((e as Error).message)
      if (!aplica) setFisier(null)
    } finally {
      setLucreaza(false)
    }
  }

  const rand = 'flex min-h-11 w-full items-center gap-3 px-3 py-2 text-left hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none'
  const noi = citit?.evenimente.filter((e) => !e.exista) ?? []

  return (
    <div ref={cutie}>
      <button
        type="button"
        onClick={() => {
          setGata(null)
          setDeschis((d) => !d)
        }}
        aria-haspopup="dialog"
        aria-expanded={deschis}
        aria-label="Importă evenimente din CSV sau ICS"
        title="Importă evenimente (CSV sau ICS)"
        className={`pixel-frame pixel-press flex h-11 w-11 shrink-0 items-center justify-center bg-surface-2 hover:text-accent hover:[--px-c:var(--color-accent)] ${
          deschis ? 'text-accent [--px-c:var(--color-accent)]' : 'text-ink-muted'
        }`}
      >
        <UploadIcon className="h-4 w-4" />
      </button>

      {deschis && (
        <div
          role="dialog"
          aria-label="Importă în calendar"
          className="pixel-frame absolute inset-x-0 top-full z-30 mt-2 bg-surface p-1 @2xl:left-auto @2xl:w-96"
        >
          <div className="px-3 pb-1 pt-2 text-xs font-semibold text-accent">Importă în calendar</div>

          {!citit && (
            <>
              <a href={`${URL_IMPORT}/model`} download className={rand}>
                <span className="w-4 shrink-0 text-center text-lg leading-none text-accent" aria-hidden="true">↓</span>
                <span>
                  <span className="block text-sm text-ink">Descarcă modelul</span>
                  <span className="block text-xs text-ink-muted">un CSV cu exemple, de completat în Excel sau Sheets</span>
                </span>
              </a>
              <input
                ref={input}
                id="importa-calendar-fisier"
                type="file"
                accept=".csv,.ics,text/csv,text/calendar"
                className="sr-only"
                onChange={(e) => {
                  const f = e.target.files?.[0]
                  if (!f) return
                  setFisier(f)
                  setGata(null)
                  void trimite(f, false)
                }}
              />
              <label htmlFor="importa-calendar-fisier" className={`${rand} cursor-pointer`}>
                <UploadIcon className="h-4 w-4 shrink-0 text-accent" />
                <span>
                  <span className="block text-sm text-ink">{lucreaza ? 'Se citește…' : 'Alege fișierul'}</span>
                  <span className="block text-xs text-ink-muted">.csv (modelul, Google Calendar) sau .ics (orice calendar)</span>
                </span>
              </label>
            </>
          )}

          {citit && fisier && (
            <div className="space-y-3 px-3 py-2">
              <p className="break-all text-xs text-ink-muted">{fisier.name}</p>
              <p className="text-sm text-ink">
                {noi.length ? `${evenimente(noi.length)} de adăugat` : 'Nimic nou de adăugat'}
                {citit.existente > 0 && <span className="text-ink-muted"> · {citit.existente} există deja</span>}
                {citit.erori.length > 0 && <span className="text-coral"> · {citit.erori.length} cu greșeli</span>}
              </p>

              {(noi.length > 0 || citit.erori.length > 0) && (
                <ul className="max-h-64 space-y-1.5 overflow-y-auto overscroll-contain pr-1 text-xs">
                  {citit.erori.map((e) => (
                    <li key={`e${e.rand}`} className="text-coral">
                      <span className="font-mono">rândul {e.rand}</span>: {e.mesaj}
                    </li>
                  ))}
                  {noi.map((e) => (
                    <li key={e.rand} className="flex items-start gap-2">
                      <span aria-hidden="true" className="mt-1 h-2.5 w-2.5 shrink-0" style={{ background: CATEGORII[e.categorie].culoare }} />
                      <span className="min-w-0">
                        <span className="block truncate text-ink" title={e.titlu}>{e.titlu}</span>
                        <span className="block truncate text-ink-muted">
                          {cand(e)}
                          {e.loc && ` · ${e.loc}`}
                        </span>
                        {e.avertismente.map((a) => (
                          <span key={a} className="block text-gold">{a}</span>
                        ))}
                      </span>
                    </li>
                  ))}
                </ul>
              )}

              <p className="text-xs text-ink-muted">Se adaugă ca evenimente publice; le poți modifica apoi din calendar.</p>
              <div className="grid grid-cols-2 gap-2">
                <Buton varianta="primar" disabled={lucreaza || noi.length === 0} onClick={() => void trimite(fisier, true)}>
                  {lucreaza ? 'Se importă…' : `Importă ${noi.length}`}
                </Buton>
                <Buton disabled={lucreaza} onClick={reseteaza}>
                  Alt fișier
                </Buton>
              </div>
            </div>
          )}

          {eroare && (
            <p role="alert" className="px-3 py-2 text-xs text-coral">
              {eroare}
            </p>
          )}
          {gata && (
            <p role="status" className="px-3 py-2 text-xs text-grass">
              {gata}
            </p>
          )}
        </div>
      )}
    </div>
  )
}
