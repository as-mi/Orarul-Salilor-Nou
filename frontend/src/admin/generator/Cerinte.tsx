import { useMemo, useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import type { Cerinta, Coprofesor, ElementNomenclator, Resurse, Vocabular } from './api'
import { AlegeNomenclator } from './Nomenclator'

const PE_PAGINA = 50

/* Cerințele: ce activități trebuie ținute. Se editează durata, tiparul, profesorul, sala. */
export function Cerinte({ pid, voc }: { pid: number; voc: Vocabular }) {
  const { data, eroare, reincarca } = useApi<Cerinta[]>(`/api/admin/generator/${pid}/cerinte`)
  const res = useApi<Resurse>(`/api/admin/generator/${pid}/resurse`)
  const [filtru, setFiltru] = useState('')
  const [pagina, setPagina] = useState(0)
  const [ales, setAles] = useState<number | null>(null)

  const lista = useMemo(() => {
    const f = filtru.trim().toLowerCase()
    return (data ?? []).filter(
      (c) =>
        !f ||
        [c.materie, c.tip, c.formatiune, c.profesor ?? '', ...c.coprofesori.map((x) => x.nume ?? ''), ...c.legate].some((x) => x.toLowerCase().includes(f)),
    )
  }, [data, filtru])
  const pagini = Math.max(1, Math.ceil(lista.length / PE_PAGINA))
  const vizibile = lista.slice(pagina * PE_PAGINA, (pagina + 1) * PE_PAGINA)
  const cerinta = data?.find((c) => c.id === ales) ?? null

  return (
    <>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {cerinta && res.data && (
        <Editor
          key={cerinta.id}
          c={cerinta}
          voc={voc}
          res={res.data}
          onInchide={() => setAles(null)}
          onSalvat={reincarca}
        />
      )}
      <Sectiune titlu={`Cerințe${data ? ` (${lista.length})` : ''}`}>
        <input
          className={`${INPUT} mb-4 max-w-md`}
          placeholder="caută după materie, formațiune, profesor…"
          aria-label="Caută cerințe"
          value={filtru}
          onChange={(e) => {
            setFiltru(e.target.value)
            setPagina(0)
          }}
        />
        {!data ? (
          <SeIncarca />
        ) : data.length === 0 ? (
          <p className="text-sm text-ink-muted">Nicio cerință: preia-le din orarul publicat (Pregătire).</p>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[820px] text-left text-sm">
                <thead className="text-xs text-ink-muted">
                  <tr>
                    <th className="py-2 pr-3">Materia</th>
                    <th className="py-2 pr-3">Pentru</th>
                    <th className="py-2 pr-3">Profesor</th>
                    <th className="py-2 pr-3">Durată</th>
                    <th className="py-2 pr-3">Frecvență</th>
                    <th className="py-2 pr-3">Sală</th>
                    <th className="py-2" />
                  </tr>
                </thead>
                <tbody>
                  {vizibile.map((c) => (
                    <tr key={c.id} className={`border-t border-line/50 ${ales === c.id ? 'bg-surface-2' : ''}`}>
                      <td className="py-1.5 pr-3 text-ink">
                        {c.materie} <span className="text-ink-muted">{c.tip}</span>
                      </td>
                      <td className="py-1.5 pr-3 text-ink-muted">
                        {c.formatiune}
                        {c.pachet && (
                          <span className="ml-1">
                            <Insigna>pachet</Insigna>
                          </span>
                        )}
                        {c.legate.length > 0 && <div className="text-xs">+ {c.legate.join(', ')}</div>}
                      </td>
                      <td className="py-1.5 pr-3 text-ink-muted">
                        {c.profesor ?? (c.id_cerinta ? <span className="text-gold">de repartizat</span> : '-')}
                        {c.coprofesori.map((x) => (
                          <span key={x.id_profesor}>
                            {' / '}
                            {x.nume}
                            {x.saptamani && <span className="text-xs"> ({x.saptamani})</span>}
                          </span>
                        ))}
                        {c.id_cerinta && (
                          <span className="ml-1">
                            <Insigna ton={c.profesor_fixat ? 'avertisment' : 'info'}>
                              {c.profesor_fixat ? 'fixat' : 'plan'}
                            </Insigna>
                          </span>
                        )}
                      </td>
                      <td className="py-1.5 pr-3 font-mono">{c.durata}h</td>
                      <td className="py-1.5 pr-3 text-ink-muted">
                        {c.tipar === 'bisaptamanal' ? 'din 2 în 2 săpt.' : 'săptămânal'}
                        {c.saptamani && <div className="text-xs">{c.saptamani}</div>}
                      </td>
                      <td className="py-1.5 pr-3 text-ink-muted">
                        {c.sala_fixa ?? voc.categorii[c.categorie_sala ?? ''] ?? '-'}
                      </td>
                      <td className="py-1.5 text-right">
                        <button
                          type="button"
                          className="min-h-10 px-2 text-accent hover:text-gold"
                          onClick={() => setAles(c.id)}
                        >
                          editează
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {pagini > 1 && (
              <div className="mt-4 flex items-center gap-3 text-sm">
                <Buton disabled={pagina === 0} onClick={() => setPagina((p) => p - 1)}>
                  ←
                </Buton>
                <span className="font-mono text-ink-muted">
                  {pagina + 1} / {pagini}
                </span>
                <Buton disabled={pagina >= pagini - 1} onClick={() => setPagina((p) => p + 1)}>
                  →
                </Buton>
              </div>
            )}
          </>
        )}
      </Sectiune>
    </>
  )
}

function Editor({
  c,
  voc,
  res,
  onInchide,
  onSalvat,
}: {
  c: Cerinta
  voc: Vocabular
  res: Resurse
  onInchide: () => void
  onSalvat: () => void
}) {
  const [f, setF] = useState({
    durata: String(c.durata),
    tipar: c.tipar,
    saptamani: c.saptamani ?? '',
    id_profesor: c.id_profesor?.toString() ?? '',
    categorie_sala: c.categorie_sala ?? '',
    id_sala_fixa: c.id_sala_fixa?.toString() ?? '',
    nr_studenti: c.nr_studenti?.toString() ?? '',
  })
  const [fixat, setFixat] = useState(c.profesor_fixat)
  const [coprofi, setCoprofi] = useState<Coprofesor[]>(c.coprofesori)
  const [eroare, setEroare] = useState<string | null>(null)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((x) => ({ ...x, [k]: e.target.value }))

  const salveaza = async () => {
    try {
      await api.put(`/api/admin/generator/cerinte/${c.id}`, {
        durata: Number(f.durata),
        tipar: f.tipar,
        saptamani: f.saptamani || null,
        id_profesor: f.id_profesor ? Number(f.id_profesor) : null,
        categorie_sala: f.categorie_sala || null,
        id_sala_fixa: f.id_sala_fixa ? Number(f.id_sala_fixa) : null,
        nr_studenti: f.nr_studenti ? Number(f.nr_studenti) : null,
        coprofesori: f.id_profesor
          ? coprofi.map((x) => ({ id_profesor: x.id_profesor, saptamani: x.saptamani?.trim() || null }))
          : [],
        ...(c.id_cerinta ? { profesor_fixat: fixat } : {}),
      })
      onSalvat()
      onInchide()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  return (
    <Sectiune
      titlu={`${c.materie} ${c.tip} · ${c.formatiune}`}
      actiuni={
        <div className="flex gap-2">
          <Buton onClick={onInchide}>Renunță</Buton>
          <Buton varianta="primar" onClick={salveaza}>
            Salvează
          </Buton>
        </div>
      }
    >
      {eroare && (
        <div className="mb-4">
          <Mesaj ton="eroare">{eroare}</Mesaj>
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Camp eticheta="Durata (ore)">
          <select className={INPUT} value={f.durata} onChange={set('durata')}>
            {[1, 2, 3, 4, 5, 6].map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Frecvența" ajutor="paritatea o alege generatorul">
          <select className={INPUT} value={f.tipar} onChange={set('tipar')}>
            <option value="saptamanal">săptămânal</option>
            <option value="bisaptamanal">o dată la două săptămâni</option>
          </select>
        </Camp>
        <Camp eticheta="Săptămânile" ajutor="de exemplu „sapt 1-7”; gol = tot semestrul">
          <input className={INPUT} value={f.saptamani} onChange={set('saptamani')} maxLength={80} />
        </Camp>
        <Camp eticheta="Studenți" ajutor="gol = suma formațiunii">
          <input className={INPUT} inputMode="numeric" value={f.nr_studenti} onChange={set('nr_studenti')} />
        </Camp>
        <Camp eticheta="Profesor">
          <select className={INPUT} value={f.id_profesor} onChange={set('id_profesor')}>
            <option value="">(fără)</option>
            {res.profesori.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nume}
              </option>
            ))}
          </select>
        </Camp>
        {c.id_cerinta && (
          <label className="flex min-h-11 items-center gap-2 self-end text-sm text-ink-muted">
            <input type="checkbox" className="h-4 w-4" checked={fixat} onChange={(e) => setFixat(e.target.checked)} />
            profesor fixat (repartizarea nu-l schimbă)
          </label>
        )}
        {f.id_profesor && (
          <div className="sm:col-span-2 lg:col-span-4">
            <AltiProfesori lista={coprofi} titular={Number(f.id_profesor)} onSchimba={setCoprofi} />
          </div>
        )}
        <Camp eticheta="Tipul de sală">
          <select className={INPUT} value={f.categorie_sala} onChange={set('categorie_sala')}>
            <option value="">după tipul activității</option>
            {Object.entries(voc.categorii).map(([k, t]) => (
              <option key={k} value={k}>
                {t}
              </option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Sală fixă" ajutor="laboratoare specializate, locații externe">
          <select className={INPUT} value={f.id_sala_fixa} onChange={set('id_sala_fixa')}>
            <option value="">(oricare din tip)</option>
            {res.sali.map((s) => (
              <option key={s.id} value={s.id}>
                {s.nume}
              </option>
            ))}
          </select>
        </Camp>
      </div>
    </Sectiune>
  )
}

/* Ceilalți profesori ai activității, lângă titular: cu săptămâni predau doar atunci (titularul
   restul), fără săptămâni predau împreună cu titularul. */
function AltiProfesori({
  lista,
  titular,
  onSchimba,
}: {
  lista: Coprofesor[]
  titular: number
  onSchimba: (l: Coprofesor[]) => void
}) {
  const [ales, setAles] = useState<ElementNomenclator | null>(null)
  const adauga = (p: ElementNomenclator | null) => {
    if (p && p.id !== titular && !lista.some((x) => x.id_profesor === p.id))
      onSchimba([...lista, { id_profesor: p.id, nume: p.nume, saptamani: '' }])
    setAles(null)
  }
  return (
    <div>
      <span className="mb-1.5 block text-xs font-semibold text-ink">
        Alți profesori{' '}
        <span className="font-normal text-ink-muted">
          (de exemplu titularul în săptămânile 1-7 și al doilea profesor în 8-14; fără săptămâni predau împreună)
        </span>
      </span>
      {lista.length > 0 && (
        <ul className="mb-2 flex flex-wrap gap-2">
          {lista.map((x) => (
            <li key={x.id_profesor} className="flex items-center gap-2 bg-canvas px-2 py-1 text-sm">
              <span className="text-ink">{x.nume}</span>
              <input
                className="w-24 bg-surface px-1 font-mono text-xs text-ink"
                aria-label={`Săptămânile în care predă ${x.nume}`}
                placeholder="sapt 8-14"
                value={x.saptamani ?? ''}
                onChange={(e) =>
                  onSchimba(lista.map((y) => (y.id_profesor === x.id_profesor ? { ...y, saptamani: e.target.value } : y)))
                }
              />
              <button
                type="button"
                aria-label={`Scoate ${x.nume}`}
                className="min-h-8 px-1 text-xs text-ink-muted hover:text-coral"
                onClick={() => onSchimba(lista.filter((y) => y.id_profesor !== x.id_profesor))}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="max-w-sm">
        <AlegeNomenclator fel="profesori" eticheta="Adaugă un profesor" ales={ales} onAlege={adauga} />
      </div>
    </div>
  )
}
