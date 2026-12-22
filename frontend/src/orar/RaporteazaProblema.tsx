import { useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { api, ApiError } from '../lib/http'
import { Buton, Camp, INPUT, Mesaj } from '../components/ui'
import { ZILE_AFISARE, type Activitate } from './api'
import type { Context } from './Grila'

const ORDINE_ZILE = Object.keys(ZILE_AFISARE)
const MESAJ_MIN = 5
const MESAJ_MAX = 1000

const eticheta = (a: Activitate) =>
  [
    `${ZILE_AFISARE[a.zi] ?? a.zi} ${a.inceput}–${a.sfarsit}`,
    a.materie + (a.tip ? ` (${a.tip})` : ''),
    a.sala,
    a.frecventa === 'SI' ? 'săpt. impare' : a.frecventa === 'SP' ? 'săpt. pare' : null,
    a.semigrupa,
    a.sectiune,
  ]
    .filter(Boolean)
    .join(' · ')

/* „Raportează o problemă”, sub orice orar (grupă, sală, profesor, „Orarul meu”): oricine, cu sau
   fără cont, semnalează ceva greșit; cine are permisiunea `sesizari` tratează din panou.
   Emailul e cerut doar vizitatorilor: un cont conectat e deja cunoscut. */
/* `langa`: ce stă pe același rând cu butonul („Setează ca grupa mea”, „Exportă”). */
export function RaporteazaProblema({ context, slug, activitati, logat, langa }: {
  context: Context
  slug: string
  activitati: Activitate[]
  logat: boolean
  langa?: ReactNode
}) {
  const [deschis, setDeschis] = useState(false)
  const [idOra, setIdOra] = useState('')
  const [mesaj, setMesaj] = useState('')
  const [contact, setContact] = useState('')
  const [website, setWebsite] = useState('')
  const [trimite, setTrimite] = useState(false)
  const [eroare, setEroare] = useState<string | null>(null)
  const [trimisa, setTrimisa] = useState(false)

  const optiuni = useMemo(
    () =>
      // tutoriatele nu sunt ore din orar (ID negativ): sesizarea se leagă doar de ore
      activitati.filter((a) => a.id > 0).sort(
        (a, b) => ORDINE_ZILE.indexOf(a.zi) - ORDINE_ZILE.indexOf(b.zi) || a.inceput.localeCompare(b.inceput),
      ),
    [activitati],
  )

  const lungime = mesaj.trim().length
  const valid = lungime >= MESAJ_MIN && lungime <= MESAJ_MAX

  async function trimiteSesizarea(e: FormEvent) {
    e.preventDefault()
    if (!valid || trimite) return
    setTrimite(true)
    setEroare(null)
    try {
      await api.post('/api/sesizari', {
        pagina: `${context}/${slug}`,
        id_ora: idOra ? Number(idOra) : null,
        mesaj: mesaj.trim(),
        contact: logat ? null : contact.trim() || null,
        website,
      })
      setTrimisa(true)
      setMesaj('')
      setIdOra('')
      setContact('')
      setDeschis(false)
    } catch (err) {
      setEroare(err instanceof ApiError ? err.message : 'Sesizarea nu a putut fi trimisă.')
    } finally {
      setTrimite(false)
    }
  }

  return (
    <div className="space-y-3">
      {trimisa && <Mesaj ton="ok">Mulțumim! Sesizarea a ajuns la administratori.</Mesaj>}
      {(!deschis || langa) && (
        <div className="relative flex flex-wrap items-center gap-3 max-sm:*:grow">
          {!deschis && (
            <Buton onClick={() => { setDeschis(true); setTrimisa(false) }} aria-expanded={false}>
              ⚑ Raportează o problemă
            </Buton>
          )}
          {langa}
        </div>
      )}
      {deschis && (
        <form onSubmit={trimiteSesizarea} className="pixel-frame relative space-y-4 bg-surface p-4 md:p-5" aria-label="Raportează o problemă">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="hud text-accent">⚑ Raportează o problemă</h2>
            <button type="button" onClick={() => setDeschis(false)} className="min-h-11 text-sm text-ink-muted hover:text-gold">
              renunță
            </button>
          </div>
          <p className="text-sm text-ink-muted">
            Ai văzut ceva greșit în orar: o sală, un profesor, o oră, o activitate care lipsește? Spune-ne și un
            administrator o verifică.
          </p>
          <Camp eticheta="Despre ce activitate e vorba?">
            <select className={INPUT} value={idOra} onChange={(e) => setIdOra(e.target.value)}>
              <option value="">— altceva / lipsește o activitate —</option>
              {optiuni.map((a) => (
                <option key={a.id} value={a.id}>
                  {eticheta(a)}
                </option>
              ))}
            </select>
          </Camp>
          <Camp eticheta="Ce e greșit?" ajutor={`${lungime}/${MESAJ_MAX} caractere, cel puțin ${MESAJ_MIN}`}>
            <textarea
              className={`${INPUT} font-sans`}
              rows={3}
              required
              minLength={MESAJ_MIN}
              maxLength={MESAJ_MAX}
              value={mesaj}
              onChange={(e) => setMesaj(e.target.value)}
              placeholder="de ex.: laboratorul s-a mutat în L.410"
            />
          </Camp>
          {!logat && (
            <Camp eticheta="Email (opțional)" ajutor="Doar dacă vrei să te putem întreba ceva despre sesizare.">
              <input
                className={INPUT}
                type="email"
                maxLength={180}
                autoComplete="email"
                value={contact}
                onChange={(e) => setContact(e.target.value)}
              />
            </Camp>
          )}
          {/* capcana pentru roboți: oamenii nu văd câmpul, cititoarele de ecran îl sar */}
          <div aria-hidden="true" className="absolute -left-[9999px] h-px w-px overflow-hidden">
            <label>
              Website
              <input type="text" tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
            </label>
          </div>
          {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
          <Buton type="submit" varianta="primar" disabled={!valid || trimite}>
            {trimite ? 'Se trimite…' : 'Trimite sesizarea'}
          </Buton>
        </form>
      )}
    </div>
  )
}
