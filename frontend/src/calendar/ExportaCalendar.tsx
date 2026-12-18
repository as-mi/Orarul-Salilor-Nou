import { useEffect, useRef, useState } from 'react'
import { CalendarIcon, ChevronIcon } from '../components/icons'
import { Buton } from '../components/ui'
import { api, useApi } from '../lib/http'
import { PanouAbonament, type Abonament } from '../orar/Exporta'

/* „Exportă” pe Calendarul ASMI, ca pe orare: fișier .ics sau abonament care se actualizează.
   Calendarul depinde de rolul celui care îl cere (serverul spune ce variante are):
   „Calendar ASMI” pentru oricine, „Calendar voluntari ASMI”, „Calendar CDDD ASMI”. Cine are
   mai multe alege din meniu; implicit e cea mai specifică. */

type Varianta = { id: string; nume: string; descriere: string }

export function ExportaCalendar() {
  const { data } = useApi<{ variante: Varianta[] }>('/api/export/calendar-asmi')
  const variante = data?.variante ?? []
  const [aleasa, setAleasa] = useState<string | null>(null)
  const [deschis, setDeschis] = useState(false)
  const [lucreaza, setLucreaza] = useState(false)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const [abonament, setAbonament] = useState<Abonament | null>(null)
  const [copiat, setCopiat] = useState(false)
  const cutie = useRef<HTMLDivElement>(null)
  const varianta = variante.find((v) => v.id === aleasa) ?? variante[variante.length - 1]

  useEffect(() => {
    if (!deschis && !abonament) return
    const inchide = () => {
      setDeschis(false)
      setAbonament(null)
    }
    const afara = (e: MouseEvent) => {
      if (cutie.current && !cutie.current.contains(e.target as Node)) inchide()
    }
    const tasta = (e: KeyboardEvent) => {
      if (e.key === 'Escape') inchide()
    }
    document.addEventListener('mousedown', afara)
    document.addEventListener('keydown', tasta)
    return () => {
      document.removeEventListener('mousedown', afara)
      document.removeEventListener('keydown', tasta)
    }
  }, [deschis, abonament])

  if (!varianta) return null

  const alege = async (ce: 'fisier' | 'abonament') => {
    setDeschis(false)
    setMesaj(null)
    setLucreaza(true)
    try {
      if (ce === 'fisier') {
        const nume = await api.descarca('/api/export/calendar-asmi/fisier', { varianta: varianta.id }, 'Calendar ASMI.ics')
        setMesaj({ ton: 'ok', text: `Am descărcat „${nume}”. Deschide-l ca să adaugi evenimentele în calendar.` })
      } else {
        setCopiat(false)
        setAbonament(await api.post<Abonament>('/api/export/calendar-asmi/abonament', { varianta: varianta.id }))
      }
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    } finally {
      setLucreaza(false)
    }
  }

  const rand = 'block min-h-11 w-full px-3 py-2 text-left hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none'

  /* pe rândul lunii (vezi `NavLuna`): când încape alături, în dreapta, cu meniul și panoul deschise
     spre stânga; altfel dedesubt, pe toată lățimea */
  return (
    <div ref={cutie} className="flex flex-col gap-2 @2xl:items-end">
      <div className="relative">
        <Buton
          className="w-full @2xl:w-auto"
          onClick={() => {
            setAbonament(null)
            setDeschis((d) => !d)
          }}
          aria-haspopup="menu"
          aria-expanded={deschis}
          disabled={lucreaza}
        >
          <CalendarIcon className="h-4 w-4" />
          {lucreaza ? 'Se pregătește…' : 'Exportă calendarul'}
          <ChevronIcon className={`h-3 w-3 ${deschis ? '-rotate-90' : 'rotate-90'}`} />
        </Buton>

        {deschis && (
          <div role="menu" aria-label="Exportă calendarul" className="pixel-frame absolute left-0 top-full z-30 mt-2 w-full bg-surface p-1 @2xl:left-auto @2xl:right-0 @2xl:w-80">
            {variante.length > 1 && (
              <div role="group" aria-label="Care calendar" className="mb-1 border-b-2 border-line pb-1">
                <div className="hud px-3 pb-1 pt-2 text-[0.65rem] text-ink-muted">Care calendar</div>
                {variante.map((v) => (
                  <button
                    key={v.id}
                    type="button"
                    role="menuitemradio"
                    aria-checked={v.id === varianta.id}
                    onClick={() => setAleasa(v.id)}
                    className={`${rand} flex items-start gap-3`}
                  >
                    <span
                      aria-hidden="true"
                      className={`mt-1 h-3 w-3 shrink-0 rounded-full border-2 ${v.id === varianta.id ? 'border-accent bg-accent' : 'border-line'}`}
                    />
                    <span>
                      <span className="block text-sm text-ink">{v.nume}</span>
                      <span className="block text-xs text-ink-muted">{v.descriere}</span>
                    </span>
                  </button>
                ))}
              </div>
            )}
            <button type="button" role="menuitem" onClick={() => void alege('fisier')} className={rand}>
              <span className="block text-sm text-ink">Adaugă în calendar</span>
              <span className="block text-xs text-ink-muted">fișier .ics cu „{varianta.nume}”, pentru Google, Apple, Outlook</span>
            </button>
            <button type="button" role="menuitem" onClick={() => void alege('abonament')} className={rand}>
              <span className="block text-sm text-ink">Abonare la calendar</span>
              <span className="block text-xs text-ink-muted">se actualizează singur când apar evenimente noi</span>
            </button>
          </div>
        )}

        {abonament && (
          <PanouAbonament
            abonament={abonament}
            copiat={copiat}
            onCopiaza={() =>
              navigator.clipboard
                .writeText(abonament.url)
                .then(() => setCopiat(true))
                .catch(() => setMesaj({ ton: 'eroare', text: 'Nu am putut copia; selectează linkul din panou.' }))
            }
            cand="când apar evenimente noi"
            dreapta
            nota={varianta.id === 'public' ? '' : 'Linkul e personal: nu-l da mai departe.'}
          />
        )}
      </div>
      {mesaj && (
        <span role="status" className={`text-xs @2xl:max-w-xs @2xl:text-right ${mesaj.ton === 'ok' ? 'text-grass' : 'text-coral'}`}>
          {mesaj.text}
        </span>
      )}
    </div>
  )
}
