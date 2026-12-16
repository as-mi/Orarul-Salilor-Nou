import { useEffect, useMemo, useState } from 'react'
import type { Activitate } from '../../orar/api'
import { ZILE_AFISARE } from '../../orar/api'
import { Grila, LegendaMaterii, culoriMaterii, type Context } from '../../orar/Grila'
import { api, dataOraRo, useApi } from '../api'
import { Buton, Camp, Cifra, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import type { Efect, PlasareV, Resurse, VariantaDetaliu, VariantaRez, Vocabular } from './api'

const SURSE: Record<VariantaRez['sursa'], string> = {
  generator: 'generată',
  orar_actual: 'orarul actual',
  manual: 'editată',
}

const pad = (n: number) => String(n).padStart(2, '0')

function caActivitate(p: PlasareV): Activitate {
  return {
    id: p.id,
    zi: p.zi,
    inceput: `${pad(p.ora)}:00`,
    sfarsit: `${pad(p.ora + p.durata)}:00`,
    materie: p.materie,
    denumire: null,
    tip: p.tip || null,
    profesor: p.profesor,
    profesor_slug: null,
    profesori: [],
    sala: p.sala,
    sala_slug: null,
    frecventa: p.paritate,
    saptamani: null,
    semigrupa: null,
    pentru: p.eticheta,
    sectiune: null,
    pentru_tip: p.pachet ? 'optional' : 'grupa',
    se_tine: null,
  }
}

/* Variantele: lista, raportul de cost, orarul pe grupă / profesor / sală, mutarea manuală a unei
   activități (cu efectul calculat înainte de salvare), blocările, re-optimizarea și publicarea. */
export function Variante({
  pid,
  voc,
  deschisa,
  onDeschide,
  onRulare,
}: {
  pid: number
  voc: Vocabular
  deschisa: number | null
  onDeschide: (id: number | null) => void
  onRulare: () => void
}) {
  const { data, eroare, reincarca } = useApi<VariantaRez[]>(`/api/admin/generator/${pid}/variante`)
  const reper = data?.find((v) => v.sursa === 'orar_actual') ?? null

  const sterge = async (v: VariantaRez) => {
    if (!window.confirm(`Ștergi varianta „${v.nume}”?`)) return
    await api.del(`/api/admin/generator/variante/${v.id}`)
    if (deschisa === v.id) onDeschide(null)
    reincarca()
  }

  return (
    <>
      <Sectiune titlu="Variante">
        {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
        {!data ? (
          <SeIncarca />
        ) : data.length === 0 ? (
          <p className="text-sm text-ink-muted">Nicio variantă: preia cerințele (Pregătire) și pornește o rulare.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="text-xs text-ink-muted">
                <tr>
                  <th className="py-2 pr-3">Varianta</th>
                  <th className="py-2 pr-3">Cost</th>
                  <th className="py-2 pr-3">Încălcări</th>
                  <th className="py-2 pr-3">Creată</th>
                  <th className="py-2" />
                </tr>
              </thead>
              <tbody>
                {data.map((v) => (
                  <tr key={v.id} className={`border-t border-line/50 ${deschisa === v.id ? 'bg-surface-2' : ''}`}>
                    <td className="py-1.5 pr-3 text-ink">
                      {v.nume} <span className="text-xs text-ink-muted">· {SURSE[v.sursa]}</span>
                      {v.publicata_la && (
                        <span className="ml-2">
                          <Insigna ton="ok">publicată</Insigna>
                        </span>
                      )}
                    </td>
                    <td className="py-1.5 pr-3 font-mono">
                      {v.cost ?? '-'}
                      {reper && v.cost !== null && reper.cost && v.id !== reper.id && (
                        <span className={`ml-2 text-xs ${v.cost <= reper.cost ? 'text-grass' : 'text-coral'}`}>
                          {v.cost <= reper.cost ? '−' : '+'}
                          {Math.abs(Math.round((1 - v.cost / reper.cost) * 100))}%
                        </span>
                      )}
                    </td>
                    <td className={`py-1.5 pr-3 font-mono ${v.incalcari ? 'text-coral' : 'text-grass'}`}>{v.incalcari}</td>
                    <td className="py-1.5 pr-3 text-xs text-ink-muted">{dataOraRo(v.creata_la)}</td>
                    <td className="py-1.5 text-right whitespace-nowrap">
                      <button type="button" className="min-h-10 px-2 text-accent hover:text-gold" onClick={() => onDeschide(v.id)}>
                        deschide
                      </button>
                      <button type="button" className="min-h-10 px-2 text-coral hover:text-gold" onClick={() => sterge(v)}>
                        șterge
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {reper && (
          <p className="mt-3 text-xs text-ink-muted">
            Procentul compară costul cu „Orarul actual” (reperul preluat din orarul publicat). Costul mai mic e mai bun.
          </p>
        )}
      </Sectiune>
      {deschisa !== null && (
        <Detaliu key={deschisa} id={deschisa} pid={pid} voc={voc} onSchimbat={reincarca} onRulare={onRulare} />
      )}
    </>
  )
}

type Vedere = 'grupa' | 'profesor' | 'sala'

function Detaliu({
  id,
  pid,
  voc,
  onSchimbat,
  onRulare,
}: {
  id: number
  pid: number
  voc: Vocabular
  onSchimbat: () => void
  onRulare: () => void
}) {
  const { data, eroare, reincarca } = useApi<VariantaDetaliu>(`/api/admin/generator/variante/${id}`)
  const [vedere, setVedere] = useState<Vedere>('grupa')
  const [entitate, setEntitate] = useState<number | null>(null)
  const [ales, setAles] = useState<number | null>(null)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)

  const optiuni = useMemo(() => {
    if (!data) return []
    if (vedere === 'grupa') return data.atomi.map((a) => ({ id: a.id, nume: a.nume }))
    if (vedere === 'profesor') return data.profesori
    return data.sali
  }, [data, vedere])

  useEffect(() => {
    if (optiuni.length && !optiuni.some((o) => o.id === entitate)) setEntitate(optiuni[0].id)
  }, [optiuni, entitate])

  const plasari = useMemo(() => {
    if (!data || entitate === null) return []
    return data.plasari.filter((p) =>
      vedere === 'grupa' ? p.atomi.includes(entitate) : vedere === 'profesor' ? (p.ids_profesori ?? [p.id_profesor]).includes(entitate) : p.id_sala === entitate,
    )
  }, [data, vedere, entitate])
  const activitati = useMemo(() => plasari.map(caActivitate), [plasari])
  const culori = useMemo(() => culoriMaterii(data?.plasari.map(caActivitate) ?? []), [data])
  const blocate = useMemo(() => new Map(data?.plasari.map((p) => [p.id, p]) ?? []), [data])
  const plasareAleasa = ales !== null ? (blocate.get(ales) ?? null) : null
  const incalcate = useMemo(
    () => new Set(data?.raport?.incalcari.flatMap((i) => i.activitati) ?? []),
    [data],
  )

  const publica = async () => {
    if (!window.confirm('Orarul public al perioadei va fi înlocuit cu această variantă. Continui?')) return
    try {
      const r = await api.post<{ ore_inserate: number }>(`/api/admin/generator/variante/${id}/publica`)
      setMesaj({ ton: 'ok', text: `Publicată: ${r.ore_inserate} ore în orarul public.` })
      reincarca()
      onSchimbat()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!data) return <SeIncarca />
  const raport = data.raport

  return (
    <>
      <Sectiune
        titlu={data.nume}
        actiuni={
          <Buton varianta="primar" disabled={!data.valida} onClick={publica} title={data.valida ? undefined : 'varianta are încălcări'}>
            Publică
          </Buton>
        }
      >
        {mesaj && (
          <div className="mb-4">
            <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>
          </div>
        )}
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Cifra eticheta="cost total" valoare={data.cost ?? '-'} />
          <Cifra eticheta="încălcări" valoare={data.incalcari} ton={data.incalcari ? 'eroare' : 'ok'} />
          <Cifra eticheta="activități" valoare={data.plasari.length} />
          <Cifra eticheta="blocate" valoare={data.plasari.filter((p) => p.blocat_timp || p.blocat_sala).length} />
        </div>
        {raport && (
          <div className="mt-4 grid gap-6 lg:grid-cols-2">
            <div>
              <h3 className="hud mb-2 text-gold">Costul pe obiective</h3>
              <table className="w-full text-sm">
                <tbody>
                  {raport.termeni.map((t) => (
                    <tr key={t.cheie} className="border-t border-line/50">
                      <td className="py-1 pr-3 text-ink-muted">{t.eticheta}</td>
                      <td className="py-1 text-right font-mono text-ink">{t.valoare}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div>
              <h3 className="hud mb-2 text-gold">Constrângeri obligatorii</h3>
              {raport.incalcari_pe_fel.length === 0 ? (
                <Mesaj ton="ok">Nicio încălcare: varianta poate fi publicată.</Mesaj>
              ) : (
                <details>
                  <summary className="cursor-pointer text-sm text-coral">
                    {raport.incalcari_pe_fel.map((f) => `${f.eticheta}: ${f.numar}`).join(' · ')}
                  </summary>
                  <ul className="mt-2 max-h-64 space-y-1 overflow-y-auto text-xs text-ink-muted">
                    {raport.incalcari.map((i, k) => (
                      <li key={k}>{i.mesaj}</li>
                    ))}
                  </ul>
                </details>
              )}
            </div>
          </div>
        )}
      </Sectiune>

      <Sectiune titlu="Orarul variantei">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <div className="w-40">
            <Camp eticheta="Vezi după">
              <select className={INPUT} value={vedere} onChange={(e) => setVedere(e.target.value as Vedere)}>
                <option value="grupa">grupă</option>
                <option value="profesor">profesor</option>
                <option value="sala">sală</option>
              </select>
            </Camp>
          </div>
          <div className="w-72 max-w-full">
            <Camp eticheta={vedere === 'grupa' ? 'Grupa / semigrupa' : vedere === 'profesor' ? 'Profesorul' : 'Sala'}>
              <select className={INPUT} value={entitate ?? ''} onChange={(e) => setEntitate(Number(e.target.value))}>
                {optiuni.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.nume}
                  </option>
                ))}
              </select>
            </Camp>
          </div>
          <p className="pb-3 text-xs text-ink-muted">Apasă o activitate ca s-o muți sau s-o blochezi.</p>
        </div>
        {activitati.length === 0 ? (
          <p className="text-sm text-ink-muted">Nicio activitate.</p>
        ) : (
          <>
            <section className="pixel-frame overflow-hidden bg-surface">
              <Grila
                activitati={activitati}
                culori={culori}
                context={vedere as Context}
                estompeaza={() => false}
                onSelect={(a) => setAles(a.id)}
                selectat={ales}
                etichete={(a) => {
                  const p = blocate.get(a.id)
                  const e = []
                  if (p?.blocat_timp || p?.blocat_sala) e.push('blocat')
                  if (incalcate.has(a.id)) e.push('⚠')
                  return e
                }}
              />
            </section>
            <div className="mt-3">
              <LegendaMaterii activitati={activitati} culori={culori} />
            </div>
          </>
        )}
      </Sectiune>

      {plasareAleasa && (
        <EditorPlasare
          key={plasareAleasa.id}
          vid={id}
          p={plasareAleasa}
          sali={data.sali}
          voc={voc}
          onInchide={() => setAles(null)}
          onSalvat={() => {
            reincarca()
            onSchimbat()
          }}
        />
      )}

      <Reoptimizare pid={pid} vid={id} data={data} onPornit={onRulare} />
    </>
  )
}

function EditorPlasare({
  vid,
  p,
  sali,
  voc,
  onInchide,
  onSalvat,
}: {
  vid: number
  p: PlasareV
  sali: VariantaDetaliu['sali']
  voc: Vocabular
  onInchide: () => void
  onSalvat: () => void
}) {
  const [f, setF] = useState({
    zi: p.zi,
    ora: String(p.ora),
    paritate: p.paritate ?? '',
    id_sala: p.id_sala?.toString() ?? '',
    blocat_timp: p.blocat_timp,
    blocat_sala: p.blocat_sala,
  })
  const [efect, setEfect] = useState<Efect | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const eligibile = sali.filter((s) => p.sali_eligibile.includes(s.id))

  const trimite = async (doarVerifica: boolean) => {
    try {
      const r = await api.put<Efect>(`/api/admin/generator/variante/${vid}/plasari/${p.id}`, {
        zi: f.zi,
        ora: Number(f.ora),
        paritate: p.bisapt ? f.paritate || null : null,
        id_sala: f.id_sala ? Number(f.id_sala) : null,
        blocat_timp: f.blocat_timp,
        blocat_sala: f.blocat_sala,
        doar_verifica: doarVerifica,
      })
      setEfect(r)
      setEroare(null)
      if (!doarVerifica) onSalvat()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  return (
    <Sectiune
      titlu={`${p.materie} ${p.tip} · ${p.eticheta}`}
      actiuni={
        <div className="flex flex-wrap gap-2">
          <Buton onClick={onInchide}>Închide</Buton>
          <Buton onClick={() => trimite(true)}>Verifică efectul</Buton>
          <Buton varianta="primar" onClick={() => trimite(false)}>
            Salvează
          </Buton>
        </div>
      }
    >
      <p className="mb-4 text-sm text-ink-muted">
        {p.profesor ?? 'fără profesor'} · {p.durata} ore · {voc.categorii[p.categorie] ?? p.categorie}
      </p>
      {eroare && (
        <div className="mb-4">
          <Mesaj ton="eroare">{eroare}</Mesaj>
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Camp eticheta="Ziua">
          <select className={INPUT} value={f.zi} onChange={(e) => setF((x) => ({ ...x, zi: e.target.value }))}>
            {voc.zile.map((z) => (
              <option key={z} value={z}>
                {ZILE_AFISARE[z] ?? z}
              </option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Ora de început">
          <select className={INPUT} value={f.ora} onChange={(e) => setF((x) => ({ ...x, ora: e.target.value }))}>
            {voc.ore
              .filter((o) => o + p.durata <= 20)
              .map((o) => (
                <option key={o} value={o}>
                  {o}:00–{o + p.durata}:00
                </option>
              ))}
          </select>
        </Camp>
        {p.bisapt && (
          <Camp eticheta="Săptămânile">
            <select className={INPUT} value={f.paritate} onChange={(e) => setF((x) => ({ ...x, paritate: e.target.value }))}>
              <option value="SI">impare</option>
              <option value="SP">pare</option>
            </select>
          </Camp>
        )}
        <Camp eticheta="Sala">
          <select className={INPUT} value={f.id_sala} onChange={(e) => setF((x) => ({ ...x, id_sala: e.target.value }))}>
            <option value="">(fără)</option>
            {eligibile.map((s) => (
              <option key={s.id} value={s.id}>
                {s.nume}
              </option>
            ))}
          </select>
        </Camp>
      </div>
      <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2">
        <label className="flex min-h-10 items-center gap-2 text-sm text-ink">
          <input type="checkbox" checked={f.blocat_timp} onChange={(e) => setF((x) => ({ ...x, blocat_timp: e.target.checked }))} />
          blochează ziua și ora (re-optimizarea nu le mută)
        </label>
        <label className="flex min-h-10 items-center gap-2 text-sm text-ink">
          <input type="checkbox" checked={f.blocat_sala} onChange={(e) => setF((x) => ({ ...x, blocat_sala: e.target.checked }))} />
          blochează sala
        </label>
      </div>
      {efect && (
        <div className="mt-4 space-y-2">
          <Mesaj ton={efect.dupa.valida ? 'ok' : efect.noi.length ? 'eroare' : 'avertisment'}>
            {efect.salvat ? 'Salvat. ' : 'Doar verificat, nu e salvat. '}
            Cost {efect.inainte.cost} → {efect.dupa.cost} ({efect.dupa.cost - efect.inainte.cost >= 0 ? '+' : ''}
            {efect.dupa.cost - efect.inainte.cost}); încălcări {efect.inainte.incalcari} → {efect.dupa.incalcari}
            {efect.rezolvate ? `, ${efect.rezolvate} rezolvate` : ''}.
          </Mesaj>
          {efect.noi.length > 0 && (
            <ul className="space-y-1 text-xs text-coral">
              {efect.noi.map((n, i) => (
                <li key={i}>{n.mesaj}</li>
              ))}
            </ul>
          )}
          <p className="text-xs text-ink-muted">
            {Object.entries(efect.termeni)
              .filter(([, v]) => v)
              .map(([k, v]) => `${voc.termeni[k] ?? k} ${v > 0 ? '+' : ''}${v}`)
              .join(' · ')}
          </p>
        </div>
      )}
    </Sectiune>
  )
}

function Reoptimizare({
  pid,
  vid,
  data,
  onPornit,
}: {
  pid: number
  vid: number
  data: VariantaDetaliu
  onPornit: () => void
}) {
  const res = useApi<Resurse>(`/api/admin/generator/${pid}/resurse`)
  const [fel, setFel] = useState<'tot' | 'grupa' | 'profesor' | 'zi'>('tot')
  const [ent, setEnt] = useState('')
  const [timp, setTimp] = useState(120)
  const [eroare, setEroare] = useState<string | null>(null)

  const optiuni =
    fel === 'grupa'
      ? (res.data?.formatiuni ?? []).filter((f) => f.tip !== 'specializare').map((f) => ({ id: f.id, nume: f.nume }))
      : fel === 'profesor'
        ? data.profesori
        : fel === 'zi'
          ? ['Luni', 'Marți', 'Miercuri', 'Joi', 'Vineri'].map((z, i) => ({ id: i, nume: z }))
          : []

  const porneste = async () => {
    try {
      await api.post(`/api/admin/generator/${pid}/rulari`, {
        fel: 'reoptimizare',
        id_varianta_baza: vid,
        config: { timp, vecinatate: fel === 'tot' ? { fel } : { fel, id: Number(ent || optiuni[0]?.id) } },
      })
      onPornit()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  return (
    <Sectiune titlu="Re-optimizare" actiuni={<Buton varianta="primar" onClick={porneste}>Re-optimizează</Buton>}>
      <p className="mb-4 text-sm text-ink-muted">
        Pornește din această variantă: activitățile blocate rămân pe loc, restul se pot muta doar în vecinătatea aleasă,
        iar mutările costă (stabilitate), ca orarul să nu se schimbe mai mult decât e nevoie. Rezultatul e o variantă nouă.
      </p>
      {eroare && (
        <div className="mb-4">
          <Mesaj ton="eroare">{eroare}</Mesaj>
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-3">
        <Camp eticheta="Ce se poate mișca">
          <select
            className={INPUT}
            value={fel}
            onChange={(e) => {
              setFel(e.target.value as typeof fel)
              setEnt('')
            }}
          >
            <option value="tot">tot orarul (în afară de blocate)</option>
            <option value="grupa">o formațiune (serie, grupă, pachet)</option>
            <option value="profesor">orele unui profesor</option>
            <option value="zi">o zi</option>
          </select>
        </Camp>
        {fel !== 'tot' && (
          <Camp eticheta="Care">
            <select className={INPUT} value={ent} onChange={(e) => setEnt(e.target.value)}>
              {optiuni.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.nume}
                </option>
              ))}
            </select>
          </Camp>
        )}
        <Camp eticheta="Limita de timp">
          <select className={INPUT} value={timp} onChange={(e) => setTimp(Number(e.target.value))}>
            {[30, 60, 120, 300, 600].map((s) => (
              <option key={s} value={s}>
                {s < 60 ? `${s} secunde` : `${s / 60} minute`}
              </option>
            ))}
          </select>
        </Camp>
      </div>
    </Sectiune>
  )
}
