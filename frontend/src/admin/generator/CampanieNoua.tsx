import { useState } from 'react'
import { anUniversitarAl, api, useApi } from '../api'
import { Buton, Camp, INPUT, Mesaj, SeIncarca, Sectiune } from '../ui'
import type { ParteCampanie, RaportCampanie, SursaCampanie } from './api'

const PARTI: { id: ParteCampanie; titlu: string; ajutor: string }[] = [
  {
    id: 'structura',
    titlu: 'Structura (serii, grupe, semigrupe, pachete)',
    ajutor: 'copiată în anul nou; formațiunile care există deja sunt refolosite. În același an universitar e deja comună.',
  },
  {
    id: 'cerinte',
    titlu: 'Planul (discipline, titulari, echipe)',
    ajutor:
      'copiat din planul sursei sau, dacă sursa are doar orar, dedus din el: aceeași disciplină pe toate grupele unei serii devine o linie cu echipa celor care au ținut-o.',
  },
  { id: 'disponibilitate', titlu: 'Disponibilitatea profesorilor', ajutor: 'ca punct de plecare; o poți reimporta din CSV.' },
  { id: 'setari', titlu: 'Setările generatorului', ajutor: 'ponderile și limitele ultimei rulări terminate.' },
]

/* Campania nouă: perioada de generat și ce se refolosește dintr-o campanie trecută (oricare
   parte, toate sau niciuna). Sălile, profesorii și disciplinele sunt comune, nu se copiază. */
export function CampanieNoua({ onCreata, onInchide }: { onCreata: (pid: number) => void; onInchide: () => void }) {
  const { data } = useApi<{ campanii: SursaCampanie[] }>('/api/admin/generator/campanii/surse')
  const [an, setAn] = useState(anUniversitarAl())
  const [semestru, setSemestru] = useState('1')
  const [sursa, setSursa] = useState('')
  const [parti, setParti] = useState<ParteCampanie[]>([])
  const [raport, setRaport] = useState<RaportCampanie | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const [lucreaza, setLucreaza] = useState(false)

  const creeaza = async () => {
    setEroare(null)
    setLucreaza(true)
    try {
      const r = await api.post<RaportCampanie>('/api/admin/generator/campanii', {
        an: an.trim(),
        semestru: Number(semestru),
        id_sursa: sursa ? Number(sursa) : null,
        parti: sursa ? parti : [],
      })
      setRaport(r)
    } catch (e) {
      setEroare((e as Error).message)
    } finally {
      setLucreaza(false)
    }
  }

  const comuta = (p: ParteCampanie) => setParti((x) => (x.includes(p) ? x.filter((y) => y !== p) : [...x, p]))
  const sel = data?.campanii.find((c) => String(c.id) === sursa)

  return (
    <Sectiune
      titlu="Campanie nouă"
      actiuni={
        <Buton onClick={raport ? () => onCreata(raport.id_perioada) : onInchide}>{raport ? 'Deschide campania' : 'Renunță'}</Buton>
      }
    >
      {eroare && (
        <div className="mb-4">
          <Mesaj ton="eroare">{eroare}</Mesaj>
        </div>
      )}
      {raport ? (
        <Rezumat r={raport} />
      ) : !data ? (
        <SeIncarca />
      ) : (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-3">
            <Camp eticheta="Anul universitar" ajutor="de forma 2026-2027">
              <input className={INPUT} value={an} onChange={(e) => setAn(e.target.value)} maxLength={9} />
            </Camp>
            <Camp eticheta="Semestrul">
              <select className={INPUT} value={semestru} onChange={(e) => setSemestru(e.target.value)}>
                <option value="1">1</option>
                <option value="2">2</option>
              </select>
            </Camp>
            <Camp eticheta="Refolosește din">
              <select className={INPUT} value={sursa} onChange={(e) => setSursa(e.target.value)}>
                <option value="">(nimic, de la zero)</option>
                {data.campanii.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.an}, sem. {c.semestru}
                  </option>
                ))}
              </select>
            </Camp>
          </div>
          {sel && (
            <>
              <p className="text-sm text-ink-muted">
                {sel.grupe} formațiuni în {sel.an} · {sel.plan} linii de plan · {sel.cerinte} cerințe · {sel.ore} ore
                publicate · {sel.disponibilitate} profesori cu disponibilitate · {sel.rulari} rulări terminate
              </p>
              <fieldset className="space-y-2">
                <legend className="mb-2 text-xs font-semibold text-ink">Ce se copiază</legend>
                {PARTI.map((p) => (
                  <label key={p.id} className="flex min-h-11 cursor-pointer items-start gap-3 text-sm">
                    <input
                      type="checkbox"
                      className="mt-1 h-4 w-4 accent-[var(--color-accent)]"
                      checked={parti.includes(p.id)}
                      onChange={() => comuta(p.id)}
                    />
                    <span>
                      <span className="text-ink">{p.titlu}</span>
                      <span className="block text-xs text-ink-muted">{p.ajutor}</span>
                    </span>
                  </label>
                ))}
              </fieldset>
            </>
          )}
          <Buton varianta="primar" disabled={lucreaza} onClick={creeaza}>
            {lucreaza ? 'Se creează…' : 'Creează campania'}
          </Buton>
        </div>
      )}
    </Sectiune>
  )
}

function Rezumat({ r }: { r: RaportCampanie }) {
  const randuri: string[] = []
  randuri.push(r.creata ? 'Perioada a fost creată.' : 'Perioada exista deja (din importul orarului) și a fost refolosită.')
  if (r.structura.acelasi_an) randuri.push('Structura: același an universitar, formațiunile sunt deja comune.')
  else if (r.structura.create !== undefined)
    randuri.push(
      `Structura: ${r.structura.create} formațiuni create, ${r.structura.refolosite} refolosite, ${r.structura.pachete} pachete configurate.`,
    )
  if (r.cerinte.linii !== undefined)
    randuri.push(
      `Planul (${r.cerinte.fel === 'dedus' ? 'dedus din orar' : 'copiat'}): ${r.cerinte.linii} linii, ${r.cerinte.cu_echipa} cu echipă, ${r.cerinte.activitati} activități.`,
    )
  if (r.disponibilitate.profesori !== undefined)
    randuri.push(`Disponibilitate: ${r.disponibilitate.profesori} profesori copiați (${r.disponibilitate.ore} ore marcate).`)
  if (r.setari.copiate) randuri.push(`Setări: din rularea #${r.setari.din_rularea}.`)
  const avert = [...r.avertismente, ...(r.cerinte.avertismente ?? [])]
  return (
    <div className="space-y-3">
      <Mesaj ton="ok">
        <ul className="space-y-1">
          {randuri.map((t) => (
            <li key={t}>{t}</li>
          ))}
        </ul>
      </Mesaj>
      {avert.length > 0 && (
        <Mesaj ton="avertisment">
          <ul className="space-y-1">
            {avert.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </Mesaj>
      )}
    </div>
  )
}
