import { useEffect, useState } from 'react'
import { api, dataOraRo, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { ETICHETE_ETAPA, ETICHETE_STARE, type Rulare, type RulareCompleta, type VariantaRez, type Vocabular } from './api'

const LIMITE = [
  { s: 60, t: '1 minut' },
  { s: 180, t: '3 minute' },
  { s: 300, t: '5 minute' },
  { s: 600, t: '10 minute' },
  { s: 1200, t: '20 minute' },
  { s: 1800, t: '30 minute' },
]

const TON_STARE: Record<Rulare['stare'], 'info' | 'ok' | 'eroare' | 'avertisment'> = {
  in_asteptare: 'info',
  ruleaza: 'info',
  terminata: 'ok',
  esuata: 'eroare',
  anulata: 'avertisment',
}

/* Rulările generatorului: pornire (cu limita de timp, limitele zilnice, familiile relaxate,
   ponderile), progresul în timp real, anularea și rezultatul (sau conflictul care o face imposibilă). */
export function Rulari({ pid, voc, onDeschide }: { pid: number; voc: Vocabular; onDeschide: (id: number) => void }) {
  const { data, eroare, reincarca } = useApi<Rulare[]>(`/api/admin/generator/${pid}/rulari`)
  const [deschisa, setDeschisa] = useState<number | null>(null)
  const active = data?.some((r) => r.stare === 'ruleaza' || r.stare === 'in_asteptare')

  useEffect(() => {
    if (!active) return
    const t = setInterval(reincarca, 2000)
    return () => clearInterval(t)
  }, [active, reincarca])

  const anuleaza = async (id: number) => {
    await api.post(`/api/admin/generator/rulari/${id}/anuleaza`)
    reincarca()
  }

  return (
    <>
      <Pornire pid={pid} voc={voc} onPornit={reincarca} />
      <Sectiune titlu="Rulări">
        {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
        {!data ? (
          <SeIncarca />
        ) : data.length === 0 ? (
          <p className="text-sm text-ink-muted">Nicio rulare încă.</p>
        ) : (
          <ul className="space-y-3">
            {data.map((r) => (
              <li key={r.id} className="bg-surface-2 p-3">
                <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                  <span className="font-mono text-ink">#{r.id}</span>
                  <span className="text-sm text-ink">{r.fel}</span>
                  <Insigna ton={TON_STARE[r.stare]}>{ETICHETE_STARE[r.stare]}</Insigna>
                  {r.stare === 'ruleaza' && r.etapa && (
                    <span className="text-sm text-gold">{ETICHETE_ETAPA[r.etapa] ?? r.etapa}</span>
                  )}
                  {r.cost !== null && <span className="font-mono text-sm text-ink-muted">cost {r.cost}</span>}
                  <span className="text-xs text-ink-muted">{dataOraRo(r.creata_la)}</span>
                  <span className="ml-auto flex flex-wrap gap-2">
                    {(r.stare === 'ruleaza' || r.stare === 'in_asteptare') && (
                      <Buton varianta="pericol" disabled={r.anulare} onClick={() => anuleaza(r.id)}>
                        {r.anulare ? 'se oprește…' : 'Anulează'}
                      </Buton>
                    )}
                    {r.id_varianta_rezultat && (
                      <Buton varianta="primar" onClick={() => onDeschide(r.id_varianta_rezultat!)}>
                        Deschide varianta
                      </Buton>
                    )}
                    <Buton onClick={() => setDeschisa(deschisa === r.id ? null : r.id)} aria-expanded={deschisa === r.id}>
                      {deschisa === r.id ? 'Ascunde' : 'Detalii'}
                    </Buton>
                  </span>
                </div>
                {r.stare === 'ruleaza' && r.limita && (
                  <div className="mt-2 h-2 bg-canvas" aria-hidden="true">
                    <div className="h-2 bg-accent" style={{ width: `${Math.min(100, ((r.timp ?? 0) / r.limita) * 100)}%` }} />
                  </div>
                )}
                {r.mesaj && r.stare !== 'ruleaza' && <p className="mt-2 text-sm text-ink-muted">{r.mesaj}</p>}
                {deschisa === r.id && <Detalii id={r.id} activa={r.stare === 'ruleaza'} voc={voc} />}
              </li>
            ))}
          </ul>
        )}
      </Sectiune>
    </>
  )
}

function Pornire({ pid, voc, onPornit }: { pid: number; voc: Vocabular; onPornit: () => void }) {
  const variante = useApi<VariantaRez[]>(`/api/admin/generator/${pid}/variante`)
  const [fel, setFel] = useState<'generare' | 'diagnostic'>('generare')
  const [timp, setTimp] = useState(300)
  const [maxZi, setMaxZi] = useState(String(voc.implicit.max_ore_zi))
  const [maxLegate, setMaxLegate] = useState(String(voc.implicit.max_ore_legate))
  const [elastic, setElastic] = useState<string[]>([])
  const [faraAcces, setFaraAcces] = useState(false)
  const [baza, setBaza] = useState('')
  const [ponderi, setPonderi] = useState<Record<string, string>>(
    Object.fromEntries(Object.entries(voc.ponderi).map(([k, v]) => [k, String(v)])),
  )
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  // setările copiate dintr-o campanie trecută devin valorile implicite
  const setari = useApi<{ config: Record<string, unknown> | null }>(`/api/admin/generator/${pid}/setari`)
  useEffect(() => {
    const c = setari.data?.config
    if (!c) return
    if (typeof c.timp === 'number') setTimp(c.timp)
    if (typeof c.max_ore_zi === 'number') setMaxZi(String(c.max_ore_zi))
    if (typeof c.max_ore_legate === 'number') setMaxLegate(String(c.max_ore_legate))
    if (Array.isArray(c.elastic)) setElastic(c.elastic as string[])
    if (c.ponderi && typeof c.ponderi === 'object')
      setPonderi((x) => ({
        ...x,
        ...Object.fromEntries(Object.entries(c.ponderi as Record<string, number>).map(([k, v]) => [k, String(v)])),
      }))
  }, [setari.data])
  const relaxabile = Object.entries(voc.familii).filter(([k]) => !['blocari', 'capacitate'].includes(k))

  const porneste = async () => {
    try {
      const r = await api.post<Rulare>(`/api/admin/generator/${pid}/rulari`, {
        fel,
        id_varianta_baza: baza ? Number(baza) : null,
        config: {
          timp,
          max_ore_zi: Number(maxZi),
          max_ore_legate: Number(maxLegate),
          elastic,
          dezactivate: faraAcces ? ['acces_optionale'] : [],
          ponderi: Object.fromEntries(Object.entries(ponderi).map(([k, v]) => [k, Number(v) || 0])),
        },
      })
      setMesaj({ ton: 'ok', text: `Rularea #${r.id} a intrat în coadă.` })
      onPornit()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  return (
    <Sectiune titlu="Pornește o rulare" actiuni={<Buton varianta="primar" onClick={porneste}>Pornește</Buton>}>
      {mesaj && (
        <div className="mb-4">
          <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Camp eticheta="Ce face">
          <select className={INPUT} value={fel} onChange={(e) => setFel(e.target.value as typeof fel)}>
            <option value="generare">generează un orar</option>
            <option value="diagnostic">doar diagnostic (de ce nu iese)</option>
          </select>
        </Camp>
        <Camp eticheta="Limita de timp">
          <select className={INPUT} value={timp} onChange={(e) => setTimp(Number(e.target.value))}>
            {LIMITE.map((l) => (
              <option key={l.s} value={l.s}>
                {l.t}
              </option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Max. ore pe zi">
          <input className={INPUT} inputMode="numeric" value={maxZi} onChange={(e) => setMaxZi(e.target.value.replace(/\D/g, ''))} />
        </Camp>
        <Camp eticheta="Max. ore legate">
          <input className={INPUT} inputMode="numeric" value={maxLegate} onChange={(e) => setMaxLegate(e.target.value.replace(/\D/g, ''))} />
        </Camp>
        <Camp eticheta="Blocări din varianta" ajutor="orele blocate rămân pe loc">
          <select className={INPUT} value={baza} onChange={(e) => setBaza(e.target.value)}>
            <option value="">(niciuna)</option>
            {(variante.data ?? []).map((v) => (
              <option key={v.id} value={v.id}>
                {v.nume}
              </option>
            ))}
          </select>
        </Camp>
      </div>
      <fieldset className="mt-4">
        <legend className="mb-2 text-xs font-semibold text-ink">
          Mod elastic: încălcarea costă foarte mult, în loc să fie interzisă (util când nu iese nimic)
        </legend>
        <div className="flex flex-wrap gap-x-5 gap-y-2">
          {relaxabile.map(([k, t]) => (
            <label key={k} className="flex min-h-10 items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                checked={elastic.includes(k)}
                onChange={(e) => setElastic((x) => (e.target.checked ? [...x, k] : x.filter((y) => y !== k)))}
              />
              {t}
            </label>
          ))}
          <label className="flex min-h-10 items-center gap-2 text-sm text-ink">
            <input type="checkbox" checked={faraAcces} onChange={(e) => setFaraAcces(e.target.checked)} />
            ignoră accesul la opționale
          </label>
        </div>
      </fieldset>
      <details className="mt-4">
        <summary className="cursor-pointer text-sm text-accent">Ponderile obiectivelor</summary>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Object.keys(voc.ponderi).map((k) => (
            <Camp key={k} eticheta={voc.termeni[k] ?? k}>
              <input
                className={INPUT}
                inputMode="numeric"
                value={ponderi[k]}
                onChange={(e) => setPonderi((x) => ({ ...x, [k]: e.target.value.replace(/\D/g, '') }))}
              />
            </Camp>
          ))}
        </div>
      </details>
    </Sectiune>
  )
}

function Detalii({ id, activa, voc }: { id: number; activa: boolean; voc: Vocabular }) {
  const { data, reincarca } = useApi<RulareCompleta>(`/api/admin/generator/rulari/${id}`)
  useEffect(() => {
    if (!activa) return
    const t = setInterval(reincarca, 2000)
    return () => clearInterval(t)
  }, [activa, reincarca])
  if (!data) return <SeIncarca />
  const istoric = data.progres?.istoric ?? []
  const conf = data.rezultat?.conflicte
  return (
    <div className="mt-3 space-y-3 border-t border-line/50 pt-3 text-sm">
      {istoric.length > 1 && <Curba istoric={istoric} />}
      {data.progres?.model && (
        <p className="text-xs text-ink-muted">
          model: {data.progres.model.variabile.toLocaleString('ro')} variabile,{' '}
          {data.progres.model.constrangeri.toLocaleString('ro')} constrângeri
        </p>
      )}
      {conf && conf.nucleu.length > 0 && (
        <Mesaj ton="eroare">
          <p className="mb-2">
            Nu pot fi satisfăcute simultan{conf.minim ? '' : ' (nucleu posibil incomplet, timpul s-a terminat)'}:
          </p>
          <ul className="list-inside list-disc space-y-1">
            {conf.nucleu.map((e, i) => (
              <li key={i}>
                <span className="text-gold">{e.eticheta}:</span> {e.descriere}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-ink-muted">
            Relaxează una dintre ele (date, disponibilitate sau modul elastic) și pornește din nou.
          </p>
        </Mesaj>
      )}
      {conf && conf.nucleu.length === 0 && <Mesaj ton="info">{conf.mesaj}</Mesaj>}
      {(data.rezultat?.preverificari ?? [])
        .filter((c) => c.nivel === 'eroare')
        .map((c, i) => (
          <Mesaj key={i} ton="eroare">
            {c.mesaj}
          </Mesaj>
        ))}
      {data.rezultat?.etape && (
        <ul className="space-y-1 font-mono text-xs text-ink-muted">
          {data.rezultat.etape.map((e, i) => (
            <li key={i}>
              {ETICHETE_ETAPA[String(e.etapa)] ?? String(e.etapa)}:{' '}
              {Object.entries(e)
                .filter(([k]) => k !== 'etapa')
                .map(([k, v]) => `${k} ${v}`)
                .join(' · ')}
            </li>
          ))}
        </ul>
      )}
      {data.config && (
        <p className="text-xs text-ink-muted">
          limită {String(data.config.timp)} s
          {Array.isArray(data.config.elastic) && data.config.elastic.length > 0 &&
            ` · elastic: ${(data.config.elastic as string[]).map((f) => voc.familii[f] ?? f).join(', ')}`}
        </p>
      )}
    </div>
  )
}

/* Costul celei mai bune soluții în timp. */
function Curba({ istoric }: { istoric: [number, number][] }) {
  const L = 480
  const H = 80
  const tMax = Math.max(...istoric.map(([t]) => t), 1)
  const cs = istoric.map(([, c]) => c)
  const cMin = Math.min(...cs)
  const cMax = Math.max(...cs)
  const y = (c: number) => (cMax === cMin ? H / 2 : 4 + ((c - cMin) / (cMax - cMin)) * (H - 8))
  const d = istoric.map(([t, c], i) => `${i ? 'L' : 'M'}${((t / tMax) * L).toFixed(1)} ${(H - y(c)).toFixed(1)}`).join(' ')
  return (
    <figure>
      <svg viewBox={`0 0 ${L} ${H}`} className="h-20 w-full max-w-xl bg-canvas" role="img" aria-label="Costul în timp">
        <path d={d} fill="none" stroke="var(--color-gold)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      <figcaption className="mt-1 text-xs text-ink-muted">
        costul în timp: de la {cMax} la {cMin} în {Math.round(tMax)} s
      </figcaption>
    </figure>
  )
}
