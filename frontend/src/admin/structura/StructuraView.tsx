import { useEffect, useState, type FormEvent } from 'react'
import { PlusIcon, TrashIcon } from '../../components/icons'
import {
  anUniversitarAl,
  api,
  dataRo,
  useApi,
  type AniStructura,
  type PerioadaStructura,
  type Structura,
  type Termen,
} from '../api'
import { AdminPage, Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'

type Formular = {
  fel: string
  semestru: string // '1' | '2' | '' (tot anul)
  nume: string
  data_inceput: string
  data_sfarsit: string
  saptamana: string
  pentru: string
}

const GOL: Formular = {
  fel: 'didactica',
  semestru: '1',
  nume: '',
  data_inceput: '',
  data_sfarsit: '',
  saptamana: '',
  pentru: 'toti',
}

const GRUPURI: { cheie: string; titlu: string }[] = [
  { cheie: '1', titlu: 'Semestrul 1' },
  { cheie: '2', titlu: 'Semestrul 2' },
  { cheie: '', titlu: 'Tot anul' },
]

export function MesajTermen({ t }: { t: Termen }) {
  if (t.stare === 'ok') return <Mesaj ton="ok">Structura anului {t.an} e completă.</Mesaj>
  const termen = dataRo(t.termen)
  if (t.stare === 'intarziat')
    return (
      <Mesaj ton="eroare">
        Structura anului {t.an} trebuia completată până pe {termen} (acum {-t.zile_ramase} zile). Până atunci
        săptămânile se numără doar din ancore, dacă există.
      </Mesaj>
    )
  return (
    <Mesaj ton="avertisment">
      Structura anului {t.an} trebuie completată până pe {termen}: mai sunt {t.zile_ramase}{' '}
      {t.zile_ramase === 1 ? 'zi' : 'zile'}.
    </Mesaj>
  )
}

/* Perioadele unui an dintr-un CSV. Totul sau nimic: un rând greșit și nu se salvează nimic. */
function ImportCsv({ an, onImportat }: { an: string; onImportat: (s: Structura) => void }) {
  const [fisier, setFisier] = useState<File | null>(null)
  const [inlocuieste, setInlocuieste] = useState(false)
  const [lucreaza, setLucreaza] = useState(false)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const [cheieInput, setCheieInput] = useState(0)

  useEffect(() => {
    setFisier(null)
    setMesaj(null)
    setCheieInput((k) => k + 1)
  }, [an])

  const importa = async () => {
    if (!fisier) return
    if (inlocuieste && !window.confirm(`Ștergi toate perioadele anului ${an} și le pui pe cele din fișier?`)) return
    const date = new FormData()
    date.set('an', an)
    date.set('fisier', fisier)
    date.set('inlocuieste', String(inlocuieste))
    setLucreaza(true)
    try {
      const rez = await api.form<Structura & { importate: number }>('/api/admin/structura/import', date)
      onImportat(rez)
      setMesaj({
        ton: 'ok',
        text: `Am importat ${rez.importate} ${rez.importate === 1 ? 'perioadă' : 'perioade'}${inlocuieste ? ', în locul celor de dinainte' : ''}.`,
      })
      setFisier(null)
      setCheieInput((k) => k + 1)
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    } finally {
      setLucreaza(false)
    }
  }

  return (
    <Sectiune
      titlu="Import din CSV"
      actiuni={
        <a className="text-sm text-accent hover:text-gold" href={`/api/admin/structura/sablon.csv?an=${encodeURIComponent(an)}`}>
          descarcă șablonul
        </a>
      }
    >
      <p className="mb-3 text-sm text-ink-muted">
        Un rând pe perioadă: <code className="break-all font-mono text-ink">fel;semestru;nume;inceput;sfarsit;saptamana;pentru</code>.
        Felul e <code className="font-mono text-ink">didactica</code>, <code className="font-mono text-ink">vacanta</code>,{' '}
        <code className="font-mono text-ink">sesiune</code>, <code className="font-mono text-ink">restante</code>,{' '}
        <code className="font-mono text-ink">licenta</code> sau <code className="font-mono text-ink">liber</code>; datele
        zz.ll.aaaa; semestrul, numele, săptămâna și „pentru” pot rămâne goale. Șablonul e un an {an} complet, de ajustat.
        Dacă un rând e greșit, nu se importă nimic.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <input
          key={cheieInput}
          type="file"
          accept=".csv,text/csv"
          aria-label="Fișierul CSV"
          className="text-sm text-ink-muted file:mr-3 file:min-h-11 file:border-0 file:bg-surface-2 file:px-4 file:text-ink"
          onChange={(e) => {
            setFisier(e.target.files?.[0] ?? null)
            setMesaj(null)
          }}
        />
        <label className="flex min-h-11 items-center gap-2 text-sm text-ink-muted">
          <input type="checkbox" className="h-4 w-4" checked={inlocuieste} onChange={(e) => setInlocuieste(e.target.checked)} />
          înlocuiește perioadele existente ale anului
        </label>
        <Buton varianta="primar" disabled={!fisier || lucreaza} onClick={importa}>
          {lucreaza ? 'Se importă…' : 'Importă'}
        </Buton>
      </div>
      {mesaj && (
        <div className="mt-3">
          <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>
        </div>
      )}
    </Sectiune>
  )
}

/* Structura anului universitar: perioadele (didactică, vacanțe, sesiuni...) și săptămânile rezultate. */
export function StructuraView() {
  const ani = useApi<AniStructura>('/api/admin/structura/ani')
  const [an, setAn] = useState(anUniversitarAl())
  const [anNou, setAnNou] = useState('')
  const structura = useApi<Structura>(`/api/admin/structura?an=${encodeURIComponent(an)}`)
  const [formular, setFormular] = useState<Formular>(GOL)
  const [editez, setEditez] = useState<number | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const [salveaza, setSalveaza] = useState(false)

  useEffect(() => {
    setEditez(null)
    setFormular(GOL)
    setEroare(null)
  }, [an])

  const s = structura.data
  const feluri = s?.vocabular.feluri ?? {}
  const pentru = s?.vocabular.pentru ?? {}

  const trimite = async (e: FormEvent) => {
    e.preventDefault()
    setSalveaza(true)
    setEroare(null)
    const corp = {
      an_univ: an,
      fel: formular.fel,
      semestru: formular.semestru ? Number(formular.semestru) : null,
      nume: formular.nume || null,
      data_inceput: formular.data_inceput,
      data_sfarsit: formular.data_sfarsit,
      saptamana: formular.fel === 'didactica' && formular.saptamana ? Number(formular.saptamana) : null,
      pentru: formular.pentru,
    }
    try {
      const rez =
        editez === null
          ? await api.post<Structura>('/api/admin/structura/perioade', corp)
          : await api.put<Structura>(`/api/admin/structura/perioade/${editez}`, corp)
      structura.setData(rez)
      setEditez(null)
      setFormular({ ...GOL, fel: formular.fel, semestru: formular.semestru })
      ani.reincarca()
    } catch (err) {
      setEroare((err as Error).message)
    } finally {
      setSalveaza(false)
    }
  }

  const editeaza = (p: PerioadaStructura) => {
    setEditez(p.id)
    setEroare(null)
    setFormular({
      fel: p.fel,
      semestru: p.semestru === null ? '' : String(p.semestru),
      nume: p.nume ?? '',
      data_inceput: p.data_inceput,
      data_sfarsit: p.data_sfarsit,
      saptamana: p.saptamana === null ? '' : String(p.saptamana),
      pentru: p.pentru,
    })
    document.getElementById('formular-perioada')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  const sterge = async (p: PerioadaStructura) => {
    if (!window.confirm(`Ștergi perioada „${p.nume || feluri[p.fel]}” (${dataRo(p.data_inceput)} – ${dataRo(p.data_sfarsit)})?`))
      return
    try {
      structura.setData(await api.del<Structura>(`/api/admin/structura/perioade/${p.id}`))
      ani.reincarca()
    } catch (err) {
      setEroare((err as Error).message)
    }
  }

  const listaAni = Array.from(new Set([...(ani.data?.ani.map((a) => a.an) ?? []), an])).sort().reverse()
  const camp = (k: keyof Formular) => (e: { target: { value: string } }) => setFormular({ ...formular, [k]: e.target.value })

  return (
    <AdminPage
      titlu="Structura anului"
      descriere="Calendarul anului universitar: activitatea didactică, vacanțele, sesiunile. Din perioadele didactice se numără săptămânile (pare/impare) pentru fiecare semestru. Anul trebuie completat până pe 30 septembrie."
    >
      {ani.data?.termene.filter((t) => t.stare !== 'ok').map((t) => <MesajTermen key={t.an} t={t} />)}

      <Sectiune titlu="Anul universitar">
        <div className="flex flex-wrap items-end gap-3">
          <Camp eticheta="Anul afișat">
            <select className={`${INPUT} w-44`} value={an} onChange={(e) => setAn(e.target.value)}>
              {listaAni.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
          </Camp>
          <form
            className="flex items-end gap-3"
            onSubmit={(e) => {
              e.preventDefault()
              if (/^\d{4}-\d{4}$/.test(anNou)) {
                setAn(anNou)
                setAnNou('')
              }
            }}
          >
            <Camp eticheta="Alt an">
              <input
                className={`${INPUT} w-36`}
                value={anNou}
                onChange={(e) => setAnNou(e.target.value)}
                placeholder="2027-2028"
                pattern="\d{4}-\d{4}"
              />
            </Camp>
            <Buton type="submit">Deschide</Buton>
          </form>
        </div>
        {s && (
          <div className="mt-4">
            {s.lipsa.length === 0 ? (
              <p className="text-sm text-grass">Structura e completă.</p>
            ) : (
              <div className="text-sm">
                <p className="text-ink">Ca structura să fie completă mai lipsesc:</p>
                <ul className="mt-2 space-y-1">
                  {s.lipsa.map((l) => (
                    <li key={l} className="flex items-center gap-2 text-gold">
                      <span aria-hidden="true" className="h-[6px] w-[6px] bg-gold" />
                      {l}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Sectiune>

      {structura.eroare && <Mesaj ton="eroare">{structura.eroare}</Mesaj>}
      {!s ? (
        <SeIncarca />
      ) : (
        <>
          <Sectiune titlu={`Perioadele anului ${s.an}`}>
            {s.perioade.length === 0 ? (
              <p className="text-sm text-ink-muted">Nicio perioadă încă. Importă-le dintr-un CSV sau adaugă-le cu formularul de mai jos.</p>
            ) : (
              <div className="space-y-5">
                {GRUPURI.map((g) => {
                  const lista = s.perioade.filter((p) => (p.semestru === null ? '' : String(p.semestru)) === g.cheie)
                  if (!lista.length) return null
                  return (
                    <div key={g.cheie}>
                      <h3 className="mb-2 text-xs font-semibold text-ink-muted">{g.titlu}</h3>
                      <ul className="space-y-2">
                        {lista.map((p) => (
                          <li
                            key={p.id}
                            className={`flex flex-wrap items-center gap-x-4 gap-y-2 bg-surface-2 px-3 py-2 ${editez === p.id ? 'pixel-frame-flat [--px-c:var(--color-gold)]' : ''}`}
                          >
                            <span className="min-w-40 text-sm font-semibold text-ink">
                              {p.nume || feluri[p.fel] || p.fel}
                            </span>
                            <span className="font-mono text-base text-ink-muted">
                              {dataRo(p.data_inceput)} – {dataRo(p.data_sfarsit)}
                            </span>
                            <span className="flex flex-wrap gap-2">
                              {p.nume && <Insigna>{feluri[p.fel] ?? p.fel}</Insigna>}
                              {p.saptamana !== null && <Insigna ton="avertisment">săpt. {p.saptamana}</Insigna>}
                              {p.pentru !== 'toti' && <Insigna ton="avertisment">{pentru[p.pentru]}</Insigna>}
                            </span>
                            <span className="ml-auto flex gap-2">
                              <Buton onClick={() => editeaza(p)}>Editează</Buton>
                              <Buton varianta="pericol" onClick={() => sterge(p)} aria-label="Șterge perioada">
                                <TrashIcon className="h-4 w-4" />
                              </Buton>
                            </span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )
                })}
              </div>
            )}
          </Sectiune>

          <ImportCsv
            an={s.an}
            onImportat={(rez) => {
              structura.setData(rez)
              setEditez(null)
              setFormular(GOL)
              ani.reincarca()
            }}
          />

          <Sectiune titlu={editez === null ? 'Adaugă o perioadă' : 'Editează perioada'}>
            <form id="formular-perioada" onSubmit={trimite} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Camp eticheta="Fel">
                <select className={INPUT} value={formular.fel} onChange={camp('fel')}>
                  {Object.entries(feluri).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </Camp>
              <Camp eticheta="Semestru" ajutor={formular.fel === 'didactica' ? 'obligatoriu la activitatea didactică' : undefined}>
                <select className={INPUT} value={formular.semestru} onChange={camp('semestru')}>
                  <option value="1">Semestrul 1</option>
                  <option value="2">Semestrul 2</option>
                  {formular.fel !== 'didactica' && <option value="">Tot anul</option>}
                </select>
              </Camp>
              <Camp eticheta="Început">
                <input
                  type="date"
                  className={INPUT}
                  value={formular.data_inceput}
                  min={s.limite.min}
                  max={s.limite.max}
                  onChange={camp('data_inceput')}
                  required
                />
              </Camp>
              <Camp eticheta="Sfârșit">
                <input
                  type="date"
                  className={INPUT}
                  value={formular.data_sfarsit}
                  min={formular.data_inceput || s.limite.min}
                  max={s.limite.max}
                  onChange={camp('data_sfarsit')}
                  required
                />
              </Camp>
              <Camp eticheta="Nume (opțional)" ajutor="ex. Vacanța de iarnă">
                <input className={INPUT} value={formular.nume} maxLength={80} onChange={camp('nume')} />
              </Camp>
              <Camp eticheta="Pentru">
                <select className={INPUT} value={formular.pentru} onChange={camp('pentru')}>
                  {Object.entries(pentru).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </Camp>
              {formular.fel === 'didactica' && (
                <Camp eticheta="Săptămână fixă (opțional)" ajutor="dă acest număr zilelor, fără să avanseze numărătoarea">
                  <input
                    type="number"
                    min={1}
                    max={14}
                    className={INPUT}
                    value={formular.saptamana}
                    onChange={camp('saptamana')}
                  />
                </Camp>
              )}
              <div className="flex items-end gap-3 sm:col-span-2 lg:col-span-4">
                <Buton type="submit" varianta="primar" disabled={salveaza}>
                  {editez === null && <PlusIcon className="h-4 w-4" />}
                  {salveaza ? 'Se salvează…' : editez === null ? 'Adaugă perioada' : 'Salvează modificările'}
                </Buton>
                {editez !== null && (
                  <Buton
                    onClick={() => {
                      setEditez(null)
                      setFormular(GOL)
                    }}
                  >
                    Renunță
                  </Buton>
                )}
              </div>
            </form>
            {eroare && (
              <div className="mt-4">
                <Mesaj ton="eroare">{eroare}</Mesaj>
              </div>
            )}
            <p className="mt-4 text-xs text-ink-muted">
              Perioadele trebuie să cadă între {dataRo(s.limite.min)} și {dataRo(s.limite.max)}. Dacă semestrul începe la
              mijlocul săptămânii, adaugă zilele recuperate ca perioadă didactică separată: e recunoscută automat ca
              săptămâna 1.
            </p>
          </Sectiune>

          <Sectiune titlu="Săptămânile rezultate">
            {s.saptamani.length === 0 ? (
              <p className="text-sm text-ink-muted">Fără perioade didactice, nu există încă săptămâni academice.</p>
            ) : (
              <div className="grid gap-6 lg:grid-cols-2">
                {[1, 2].map((sem) => {
                  const lista = s.saptamani.filter((w) => w.semestru === sem)
                  return (
                    <div key={sem}>
                      <h3 className="mb-2 text-xs font-semibold text-ink-muted">Semestrul {sem}</h3>
                      {lista.length === 0 ? (
                        <p className="text-sm text-ink-muted">-</p>
                      ) : (
                        <table className="w-full text-left text-sm">
                          <thead className="text-xs text-ink-muted">
                            <tr>
                              <th className="py-1 pr-3 font-semibold">Săpt.</th>
                              <th className="py-1 pr-3 font-semibold">Paritate</th>
                              <th className="py-1 font-semibold">Zile</th>
                            </tr>
                          </thead>
                          <tbody>
                            {lista.map((w) => (
                              <tr key={w.numar} className="border-t border-line/60">
                                <td className="py-1 pr-3 font-mono text-lg text-ink">{w.numar}</td>
                                <td className="py-1 pr-3">
                                  <Insigna ton={w.paritate === 'SI' ? 'info' : 'avertisment'}>
                                    {w.paritate === 'SI' ? 'SI · impară' : 'SP · pară'}
                                  </Insigna>
                                </td>
                                <td className="py-1 font-mono text-base text-ink-muted">
                                  {w.intervale.map(([a, b]) => `${dataRo(a).slice(0, 5)}–${dataRo(b).slice(0, 5)}`).join(' + ')}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </Sectiune>
        </>
      )}
    </AdminPage>
  )
}
