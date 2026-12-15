import { useState } from 'react'
import { api, ApiError, dataOraRo, useApi } from '../api'
import { AdminPage, Buton, INPUT, Insigna, Mesaj, SeIncarca } from '../ui'

type Stare = 'noua' | 'rezolvata' | 'respinsa'

export type Sesizare = {
  id: number
  creat_la: string
  stare: Stare
  /* `grupa/grupa-141`, `sala/amf-501`, `profesor/stan-f` */
  pagina: string
  activitate: string | null
  /* false: activitatea a dispărut la o reîncărcare a orarului; rămâne descrierea */
  activitatea_exista: boolean
  mesaj: string
  contact: string | null
  trimisa_de: { nume: string; email: string | null } | null
  tratata_de: string | null
  tratata_la: string | null
  nota: string | null
}

type Raspuns = { sesizari: Sesizare[]; nr_noi: number }

const STARI: Record<Stare, { t: string; ton: 'avertisment' | 'ok' | 'eroare' }> = {
  noua: { t: 'nouă', ton: 'avertisment' },
  rezolvata: { t: 'rezolvată', ton: 'ok' },
  respinsa: { t: 'respinsă', ton: 'eroare' },
}

const CONTEXT: Record<string, string> = { grupa: 'Grupa', sala: 'Sala', profesor: 'Profesorul' }

/* Coada sesizărilor (permisiunea `sesizari`): cele noi întâi, de la cea mai veche. */
export function SesizariView() {
  const [arata, setArata] = useState<'noi' | 'toate'>('noi')
  const { data, eroare, reincarca } = useApi<Raspuns>(`/api/admin/sesizari?arata=${arata}`)

  return (
    <AdminPage
      titlu="Sesizări"
      descriere="Probleme semnalate de sub orare de vizitatori și de utilizatori. Verifică, corectează orarul dacă e cazul, apoi marchează sesizarea ca rezolvată sau respinsă."
    >
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Ce sesizări arăt">
        {(['noi', 'toate'] as const).map((v) => (
          <Buton key={v} varianta={arata === v ? 'primar' : 'secundar'} aria-pressed={arata === v} onClick={() => setArata(v)}>
            {v === 'noi' ? `Noi${data ? ` (${data.nr_noi})` : ''}` : 'Toate'}
          </Buton>
        ))}
      </div>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : data.sesizari.length === 0 ? (
        <p className="text-sm text-ink-muted">{arata === 'noi' ? 'Nicio sesizare netratată.' : 'Nicio sesizare încă.'}</p>
      ) : (
        <ul className="space-y-4">
          {data.sesizari.map((s) => (
            <li key={s.id}>
              <CardSesizare s={s} onSchimbat={reincarca} />
            </li>
          ))}
        </ul>
      )}
    </AdminPage>
  )
}

function CardSesizare({ s, onSchimbat }: { s: Sesizare; onSchimbat: () => void }) {
  const [nota, setNota] = useState(s.nota ?? '')
  const [salveaza, setSalveaza] = useState(false)
  const [eroare, setEroare] = useState<string | null>(null)
  const [context, slug] = s.pagina.split('/', 2)

  async function marcheaza(stare: Stare) {
    setSalveaza(true)
    setEroare(null)
    try {
      await api.put(`/api/admin/sesizari/${s.id}`, { stare, nota })
      onSchimbat()
    } catch (e) {
      setEroare(e instanceof ApiError ? e.message : 'Nu s-a putut salva.')
    } finally {
      setSalveaza(false)
    }
  }

  return (
    <article className="pixel-frame space-y-3 bg-surface p-4 md:p-5">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
        <Insigna ton={STARI[s.stare].ton}>{STARI[s.stare].t}</Insigna>
        <a href={`/${s.pagina}`} target="_blank" rel="noreferrer" className="font-semibold text-accent hover:text-gold">
          {CONTEXT[context] ?? context} {slug}
        </a>
        <span className="text-ink-muted">{dataOraRo(s.creat_la)}</span>
      </header>
      {s.activitate && (
        <p className="text-sm text-ink-muted">
          Activitatea: <span className="text-ink">{s.activitate}</span>
          {!s.activitatea_exista && <span className="ml-2 text-gold">(nu mai e în orar)</span>}
        </p>
      )}
      <p className="whitespace-pre-wrap break-words text-ink">{s.mesaj}</p>
      <p className="text-xs text-ink-muted">
        {s.trimisa_de
          ? `Trimisă de ${s.trimisa_de.nume}${s.trimisa_de.email ? ` · ${s.trimisa_de.email}` : ''}`
          : s.contact
            ? `Vizitator · contact: ${s.contact}`
            : 'Vizitator anonim'}
        {s.tratata_de && ` · tratată de ${s.tratata_de}${s.tratata_la ? `, ${dataOraRo(s.tratata_la)}` : ''}`}
      </p>
      <label className="block">
        <span className="mb-1.5 block text-xs font-semibold text-ink">Notă (opțional)</span>
        <input className={INPUT} maxLength={500} value={nota} onChange={(e) => setNota(e.target.value)} placeholder="ce s-a făcut" />
      </label>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      <div className="flex flex-wrap gap-2">
        {s.stare === 'noua' ? (
          <>
            <Buton varianta="primar" disabled={salveaza} onClick={() => marcheaza('rezolvata')}>Rezolvată</Buton>
            <Buton varianta="pericol" disabled={salveaza} onClick={() => marcheaza('respinsa')}>Respinsă</Buton>
          </>
        ) : (
          <Buton disabled={salveaza} onClick={() => marcheaza('noua')}>Redeschide</Buton>
        )}
      </div>
    </article>
  )
}
