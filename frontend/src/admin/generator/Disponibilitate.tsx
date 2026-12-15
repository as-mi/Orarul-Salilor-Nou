import { useEffect, useMemo, useState } from 'react'
import { ZILE_AFISARE } from '../../orar/api'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Mesaj, SeIncarca, Sectiune } from '../ui'
import type { OraDisp, PrevizualizareDisp, Resurse, StareDisp, Vocabular } from './api'

type Stare = 'disponibil' | 'indisponibil' | 'preferat'
const URMATOAREA: Record<Stare, Stare> = { disponibil: 'indisponibil', indisponibil: 'preferat', preferat: 'disponibil' }
const STIL: Record<Stare, string> = {
  disponibil: 'bg-canvas text-ink-muted',
  indisponibil: 'bg-coral/70 text-void',
  preferat: 'bg-grass/70 text-void',
}

/* Disponibilitatea profesorilor: orele marcate indisponibile nu primesc activități, cele
   preferate sunt căutate. Se importă dintr-un CSV (și parțial: doar cine e în fișier) sau se
   completează aici, în numele profesorului. */
export function Disponibilitate({ pid, voc }: { pid: number; voc: Vocabular }) {
  const stare = useApi<StareDisp>(`/api/admin/generator/${pid}/disponibilitate/stare`)
  const res = useApi<Resurse>(`/api/admin/generator/${pid}/resurse`)
  const reincarca = () => {
    stare.reincarca()
    res.reincarca()
  }
  return (
    <>
      <ImportCsv pid={pid} stare={stare.data} onAplicat={reincarca} />
      <Editare pid={pid} voc={voc} res={res.data} onSalvat={reincarca} />
    </>
  )
}

const SURSE: Record<string, string> = { csv: 'CSV', admin: 'admin', copiat: 'copiat', profesor: 'profesorul' }

function ImportCsv({ pid, stare, onAplicat }: { pid: number; stare: StareDisp | null; onAplicat: () => void }) {
  const [fisier, setFisier] = useState<File | null>(null)
  const [suprascrie, setSuprascrie] = useState(false)
  const [prev, setPrev] = useState<PrevizualizareDisp | null>(null)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const [lipsaDeschisa, setLipsaDeschisa] = useState(false)

  const trimite = async (fel: 'previzualizare' | 'aplica') => {
    if (!fisier) return
    const date = new FormData()
    date.set('fisier', fisier)
    date.set('suprascrie', String(suprascrie))
    try {
      if (fel === 'previzualizare') {
        setPrev(await api.form<PrevizualizareDisp>(`/api/admin/generator/${pid}/disponibilitate/csv/previzualizare`, date))
        setMesaj(null)
      } else {
        const r = await api.form<{ profesori: number; sariti: number; necunoscuti: number }>(
          `/api/admin/generator/${pid}/disponibilitate/csv/aplica`,
          date,
        )
        setMesaj({
          ton: 'ok',
          text: `Importat pentru ${r.profesori} profesori${r.sariti ? `, ${r.sariti} păstrați (completați de mână)` : ''}${r.necunoscuti ? `, ${r.necunoscuti} nume necunoscute ignorate` : ''}.`,
        })
        setPrev(null)
        onAplicat()
      }
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const lipsa = stare?.profesori.filter((p) => p.implicat && !p.sursa) ?? []
  return (
    <Sectiune
      titlu="Import din CSV"
      actiuni={
        <a className="text-sm text-accent hover:text-gold" href="/api/admin/generator/disponibilitate/sablon">
          descarcă șablonul
        </a>
      }
    >
      <p className="mb-3 text-sm text-ink-muted">
        Un rând pe interval: <code className="font-mono text-ink">profesor;zi;de_la;pana_la;stare</code> (stare goală =
        indisponibil, sau preferat; un rând „disponibil” fără zi = disponibil oricând). Se înlocuiesc doar profesorii din
        fișier; restul rămân cum sunt.
      </p>
      {stare && (
        <p className="mb-3 text-sm">
          <span className="text-grass">{stare.completati} profesori au disponibilitatea completată</span>
          {stare.lipsa > 0 && (
            <>
              {' · '}
              <button type="button" className="text-gold underline" onClick={() => setLipsaDeschisa((x) => !x)}>
                {stare.lipsa} încă lipsesc
              </button>
            </>
          )}
        </p>
      )}
      {lipsaDeschisa && lipsa.length > 0 && <p className="mb-3 text-xs text-ink-muted">{lipsa.map((p) => p.nume).join(', ')}</p>}
      <div className="flex flex-wrap items-center gap-3">
        <input
          type="file"
          accept=".csv,text/csv"
          aria-label="Fișierul CSV"
          className="text-sm text-ink-muted file:mr-3 file:min-h-11 file:border-0 file:bg-surface-2 file:px-4 file:text-ink"
          onChange={(e) => {
            setFisier(e.target.files?.[0] ?? null)
            setPrev(null)
          }}
        />
        <label className="flex min-h-11 items-center gap-2 text-sm text-ink-muted">
          <input type="checkbox" className="h-4 w-4" checked={suprascrie} onChange={(e) => setSuprascrie(e.target.checked)} />
          suprascrie și ce s-a completat de mână
        </label>
        <Buton disabled={!fisier} onClick={() => trimite('previzualizare')}>
          Previzualizează
        </Buton>
      </div>
      {mesaj && (
        <div className="mt-3">
          <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>
        </div>
      )}
      {prev && <Previzualizare prev={prev} onImporta={() => trimite('aplica')} />}
      {stare && stare.profesori.length > 0 && (
        <details className="mt-4 text-sm">
          <summary className="min-h-11 cursor-pointer text-accent">Cine a completat și de unde</summary>
          <ul className="mt-2 grid gap-x-4 sm:grid-cols-2 lg:grid-cols-3">
            {stare.profesori.map((p) => (
              <li key={p.id} className="flex justify-between gap-2 border-b border-line/40 py-1">
                <span className="truncate text-ink">{p.nume}</span>
                <span className={p.sursa ? 'text-ink-muted' : 'text-gold'}>{p.sursa ? (SURSE[p.sursa] ?? p.sursa) : 'lipsă'}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </Sectiune>
  )
}

function Previzualizare({ prev, onImporta }: { prev: PrevizualizareDisp; onImporta: () => void }) {
  return (
    <div className="mt-4 space-y-3">
      {prev.probleme.length > 0 && (
        <Mesaj ton="eroare">
          <ul>
            {prev.probleme.map((p, i) => (
              <li key={i}>
                linia {p.linie}
                {p.coloana ? ` (${p.coloana})` : ''}: {p.mesaj}
              </li>
            ))}
          </ul>
        </Mesaj>
      )}
      {(prev.necunoscuti.length > 0 || prev.ambigui.length > 0) && (
        <Mesaj ton="avertisment">
          {prev.necunoscuti.length > 0 && (
            <div>Nume negăsite (ignorate): {prev.necunoscuti.map((n) => `${n.nume} (linia ${n.linii.join(', ')})`).join('; ')}</div>
          )}
          {prev.ambigui.length > 0 && (
            <div>Nume ambigue (ignorate): {prev.ambigui.map((a) => `${a.nume} → ${a.candidati.join(' / ')}`).join('; ')}</div>
          )}
        </Mesaj>
      )}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] text-left text-sm">
          <thead className="text-xs text-ink-muted">
            <tr>
              <th className="py-1 pr-3">Profesor</th>
              <th className="py-1 pr-3">În fișier</th>
              <th className="py-1 pr-3">Ore indisponibile</th>
              <th className="py-1 pr-3">Ore preferate</th>
              <th className="py-1">Ce se întâmplă</th>
            </tr>
          </thead>
          <tbody>
            {prev.profesori.map((p) => (
              <tr key={p.id} className="border-t border-line/40">
                <td className="py-1 pr-3 text-ink">{p.nume}</td>
                <td className="py-1 pr-3 text-ink-muted">{p.nume_csv}</td>
                <td className="py-1 pr-3 font-mono">{p.indisponibil}</td>
                <td className="py-1 pr-3 font-mono">{p.preferat}</td>
                <td className={`py-1 ${p.actiune === 'sarit' ? 'text-gold' : 'text-ink-muted'}`}>
                  {p.actiune === 'nou' ? 'se adaugă' : p.actiune === 'inlocuieste' ? 'se înlocuiește' : 'păstrat (completat de mână)'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Buton varianta="primar" disabled={!prev.valid || prev.profesori.length === 0} onClick={onImporta}>
        Importă
      </Buton>
    </div>
  )
}

function Editare({
  pid,
  voc,
  res,
  onSalvat,
}: {
  pid: number
  voc: Vocabular
  res: Resurse | null
  onSalvat: () => void
}) {
  const [filtru, setFiltru] = useState('')
  const [ales, setAles] = useState<number | null>(null)
  const lista = useMemo(
    () => (res?.profesori ?? []).filter((p) => p.nume.toLowerCase().includes(filtru.trim().toLowerCase())),
    [res, filtru],
  )
  const prof = res?.profesori.find((p) => p.id === ales) ?? null

  return (
    <div className="grid gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
      <Sectiune titlu="Profesori">
        <input
          className={INPUT}
          placeholder="caută…"
          aria-label="Caută un profesor"
          value={filtru}
          onChange={(e) => setFiltru(e.target.value)}
        />
        {!res ? (
          <div className="mt-3">
            <SeIncarca />
          </div>
        ) : (
          <ul className="mt-3 max-h-[32rem] overflow-y-auto">
            {lista.map((p) => (
              <li key={p.id}>
                <button
                  type="button"
                  onClick={() => setAles(p.id)}
                  aria-current={ales === p.id ? 'true' : undefined}
                  className={`flex min-h-10 w-full items-center justify-between gap-2 px-2 text-left text-sm ${
                    ales === p.id ? 'bg-surface-2 text-accent' : 'text-ink hover:bg-surface-2'
                  }`}
                >
                  <span className="truncate">{p.nume}</span>
                  <span className="shrink-0 font-mono text-xs text-ink-muted">
                    {p.ore}h{p.disponibilitate ? ' ●' : ''}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-3 text-xs text-ink-muted">● = disponibilitate marcată; numărul = ore de ținut pe săptămână.</p>
      </Sectiune>
      {prof ? (
        <Grila key={prof.id} pid={pid} voc={voc} prof={prof} onSalvat={onSalvat} />
      ) : (
        <Sectiune titlu="Disponibilitate">
          <p className="text-sm text-ink-muted">Alege un profesor din listă.</p>
        </Sectiune>
      )}
    </div>
  )
}

function Grila({
  pid,
  voc,
  prof,
  onSalvat,
}: {
  pid: number
  voc: Vocabular
  prof: Resurse['profesori'][number]
  onSalvat: () => void
}) {
  const url = `/api/admin/generator/${pid}/disponibilitate/${prof.id}`
  const { data } = useApi<{ ore: OraDisp[] }>(url)
  const [stari, setStari] = useState<Record<string, Stare>>({})
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const cheie = (zi: string, ora: number) => `${zi}|${ora}`

  useEffect(() => {
    if (data) setStari(Object.fromEntries(data.ore.map((o) => [cheie(o.zi, o.ora), o.stare])))
  }, [data])

  const salveaza = async () => {
    const ore = Object.entries(stari)
      .filter(([, s]) => s !== 'disponibil')
      .map(([k, s]) => {
        const [zi, ora] = k.split('|')
        return { zi, ora: Number(ora), stare: s }
      })
    try {
      await api.put(url, { ore })
      setMesaj({ ton: 'ok', text: `Salvat: ${ore.length} ore marcate.` })
      onSalvat()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const schimbaFel = async (fel: string) => {
    try {
      await api.put(`/api/admin/generator/profesori/${prof.id}`, { fel })
      onSalvat()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const libere = voc.zile.length * voc.ore.length - Object.values(stari).filter((s) => s === 'indisponibil').length

  return (
    <Sectiune
      titlu={prof.nume}
      actiuni={
        <div className="flex flex-wrap gap-2">
          <Buton onClick={() => setStari({})}>Golește</Buton>
          <Buton varianta="primar" onClick={salveaza}>
            Salvează
          </Buton>
        </div>
      }
    >
      <div className="mb-4 flex flex-wrap items-end gap-4">
        <div className="w-48">
          <Camp eticheta="Fel" ajutor="asociații au zilele compactate mai puternic">
            <select className={INPUT} value={prof.fel} onChange={(e) => schimbaFel(e.target.value)}>
              {voc.feluri_profesor.map((f) => (
                <option key={f} value={f}>
                  {f}
                </option>
              ))}
            </select>
          </Camp>
        </div>
        <p className="text-sm text-ink-muted">
          {prof.ore} ore de ținut · {libere} ore disponibile · {prof.cont ? 'are cont' : 'fără cont (placeholder)'}
        </p>
      </div>
      {mesaj && (
        <div className="mb-4">
          <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>
        </div>
      )}
      {!data ? (
        <SeIncarca />
      ) : (
        <div className="overflow-x-auto">
          <table className="border-separate border-spacing-1 text-center text-xs">
            <thead>
              <tr>
                <th />
                {voc.ore.map((o) => (
                  <th key={o} className="px-1 font-mono font-normal text-ink-muted">
                    {o}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {voc.zile.map((zi) => (
                <tr key={zi}>
                  <th className="pr-2 text-left text-sm font-normal text-accent">{ZILE_AFISARE[zi] ?? zi}</th>
                  {voc.ore.map((o) => {
                    const s = stari[cheie(zi, o)] ?? 'disponibil'
                    return (
                      <td key={o}>
                        <button
                          type="button"
                          aria-label={`${ZILE_AFISARE[zi] ?? zi} ${o}:00 – ${s}`}
                          onClick={() => setStari((x) => ({ ...x, [cheie(zi, o)]: URMATOAREA[s] }))}
                          className={`h-9 w-11 font-mono ${STIL[s]} hover:outline-2 hover:outline-gold`}
                        >
                          {s === 'indisponibil' ? '✕' : s === 'preferat' ? '★' : ''}
                        </button>
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="mt-3 text-xs text-ink-muted">
        Apasă o oră ca să treci prin: disponibil → indisponibil (✕) → preferat (★). Orele nemarcate sunt disponibile.
      </p>
    </Sectiune>
  )
}
