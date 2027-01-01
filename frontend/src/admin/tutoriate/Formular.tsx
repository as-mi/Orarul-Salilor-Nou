import { useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Mesaj, SeIncarca, Sectiune } from '../ui'
import { ChevronIcon, LockIcon, TrashIcon } from '../../components/icons'
import { IntrebariFormular } from '../../tutoriate/IntrebariFormular'
import { GrilaDisponibilitate } from '../../tutoriate/GrilaDisponibilitate'
import { ImportFormular } from './ImportFormular'
import { URL_ADMIN, type Intrebare, type IntrebareNoua, type Intrebari, type Raspunsuri, type SlotDisponibilitate, type TipIntrebare } from '../../tutoriate/api'
import { ORE, ZILE } from './GrilaPlanificare'

/* Form Builder: întrebările formularului de înscriere a tutorilor. Întrebările de sistem
   (materiile și disponibilitatea) sunt puse de pagină și nu se pot schimba de aici. */

const TIPURI: Record<TipIntrebare, string> = { text: 'Text liber', single: 'O singură alegere', multi: 'Mai multe alegeri' }
const bifa = 'h-4 w-4 accent-[var(--color-accent)]'

const SISTEM = [
  { text: 'La ce materie/materii vrei să susții tutoriat?', despre: 'Opțiunile vin din pozițiile deschise; fiecare student vede și dacă e eligibil.' },
  { text: 'Disponibilitatea ta', despre: 'Grila zilelor și orelor („Nu pot” / „Nu prefer”), folosită la planificare.' },
]

function EditorIntrebare({ q, onSalveaza, onRenunta }: { q: IntrebareNoua; onSalveaza: (q: IntrebareNoua) => Promise<void>; onRenunta: () => void }) {
  const [f, setF] = useState<IntrebareNoua>(q)
  const [optiuni, setOptiuni] = useState((q.optiuni ?? []).join('\n'))
  const [eroare, setEroare] = useState<string | null>(null)

  const salveaza = async () => {
    try {
      await onSalveaza({ ...f, optiuni: f.tip === 'text' ? [] : optiuni.split('\n') })
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  return (
    <div className="space-y-3 bg-canvas p-3">
      <div className="grid gap-3 md:grid-cols-[2fr_1fr]">
        <Camp eticheta="Întrebarea">
          <input className={INPUT} maxLength={500} value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} />
        </Camp>
        <Camp eticheta="Tipul">
          <select className={INPUT} value={f.tip} onChange={(e) => setF({ ...f, tip: e.target.value as TipIntrebare })}>
            {Object.entries(TIPURI).map(([k, t]) => (
              <option key={k} value={k}>
                {t}
              </option>
            ))}
          </select>
        </Camp>
      </div>
      {f.tip !== 'text' && (
        <Camp eticheta="Opțiunile" ajutor="Câte una pe rând.">
          <textarea className={`${INPUT} min-h-24`} value={optiuni} onChange={(e) => setOptiuni(e.target.value)} />
        </Camp>
      )}
      <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
        <input type="checkbox" className={bifa} checked={!!f.obligatorie} onChange={(e) => setF({ ...f, obligatorie: e.target.checked })} />
        Obligatorie
      </label>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      <div className="flex flex-wrap gap-2">
        <Buton varianta="primar" disabled={!f.text.trim()} onClick={() => void salveaza()}>
          Salvează
        </Buton>
        <Buton onClick={onRenunta}>Renunță</Buton>
      </div>
    </div>
  )
}

export function Formular({ cid }: { cid: number }) {
  const { data, setData, eroare } = useApi<Intrebari>(`${URL_ADMIN}/campanie/${cid}/intrebari`)
  const [editata, setEditata] = useState<number | 'noua' | null>(null)
  const [previzualizare, setPrevizualizare] = useState(false)
  const [raspunsuri, setRaspunsuri] = useState<Raspunsuri>({})
  const [sloturi, setSloturi] = useState<SlotDisponibilitate[]>([])
  const [greseala, setGreseala] = useState<string | null>(null)

  const trimite = async (cerere: Promise<Intrebari>) => {
    try {
      setData(await cerere)
      setGreseala(null)
      setEditata(null)
    } catch (e) {
      setGreseala((e as Error).message)
      throw e
    }
  }
  const muta = (i: number, cu: number) => {
    if (!data) return
    const ids = data.intrebari.map((q) => q.id)
    ;[ids[i], ids[i + cu]] = [ids[i + cu], ids[i]]
    void trimite(api.put<Intrebari>(`${URL_ADMIN}/campanie/${cid}/intrebari/ordine`, { ids })).catch(() => undefined)
  }
  const sterge = (q: Intrebare) =>
    confirm(`Ștergi întrebarea „${q.text}”?`) &&
    void trimite(api.del<Intrebari>(`${URL_ADMIN}/intrebari/${q.id}`)).catch(() => undefined)

  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!data) return <SeIncarca />

  return (
    <>
      <Sectiune
        titlu={`Întrebările formularului · ${data.intrebari.length}`}
        actiuni={
          <Buton aria-pressed={previzualizare} onClick={() => setPrevizualizare((p) => !p)}>
            {previzualizare ? 'Înapoi la editare' : 'Previzualizare'}
          </Buton>
        }
      >
        <div className="space-y-4">
          {!data.editabil && <Mesaj ton="info">Formularul nu se mai poate edita: recrutarea s-a încheiat.</Mesaj>}
          {data.editabil && data.nr_aplicatii > 0 && (
            <Mesaj ton="avertisment">
              Au fost deja trimise {data.nr_aplicatii} aplicații. O întrebare schimbată acum nu apare în răspunsurile lor.
            </Mesaj>
          )}
          {greseala && <Mesaj ton="eroare">{greseala}</Mesaj>}
          {data.editabil && data.nr_aplicatii === 0 && !previzualizare && editata === null && (
            <ImportFormular cid={cid} nrIntrebari={data.intrebari.length} onImportat={setData} />
          )}
          {previzualizare ? (
            <div className="space-y-3">
              <p className="text-sm text-ink-muted">Așa vede formularul un student (răspunsurile de aici nu se salvează).</p>
              {/* aceleași secțiuni ca pe pagina „Aplică pentru tutoriat”, pe fundalul paginii (#54) */}
              <div className="space-y-4 bg-canvas p-2 md:p-4">
                {data.intrebari.length > 0 && (
                  <Sectiune titlu="Despre tine">
                    <IntrebariFormular intrebari={data.intrebari} raspunsuri={raspunsuri} onChange={setRaspunsuri} />
                  </Sectiune>
                )}
                <Sectiune titlu={SISTEM[0].text}>
                  <p className="text-sm text-ink-muted">{SISTEM[0].despre}</p>
                </Sectiune>
                <Sectiune titlu={SISTEM[1].text}>
                  <p className="mb-3 text-sm text-ink-muted">
                    Marchează orele în care nu poți sau nu ai prefera să ții tutoriatul. Restul sunt considerate libere.
                  </p>
                  <GrilaDisponibilitate zile={ZILE} sloturi={ORE} valoare={sloturi} onChange={setSloturi} />
                </Sectiune>
              </div>
            </div>
          ) : (
            <ol className="space-y-2">
              {data.intrebari.map((q, i) =>
                editata === q.id ? (
                  <li key={q.id}>
                    <EditorIntrebare
                      q={q}
                      onRenunta={() => setEditata(null)}
                      onSalveaza={(f) => trimite(api.put<Intrebari>(`${URL_ADMIN}/intrebari/${q.id}`, f))}
                    />
                  </li>
                ) : (
                  <li key={q.id} className="flex flex-col gap-1 bg-surface-2 px-3 py-2 sm:flex-row sm:items-center sm:gap-2">
                    <span className="flex min-w-0 flex-1 items-start gap-2">
                      <span className="w-6 shrink-0 font-mono text-base text-ink-muted">{i + 1}.</span>
                      <span className="min-w-0 flex-1 break-words">
                        <span className="block text-sm text-ink">
                          {q.text}
                          {q.obligatorie && <span className="text-gold"> *</span>}
                        </span>
                        <span className="block text-xs text-ink-muted">
                          {TIPURI[q.tip]}
                          {q.optiuni.length > 0 && ` · ${q.optiuni.join(', ')}`}
                        </span>
                      </span>
                    </span>
                    {data.editabil && (
                      <span className="flex shrink-0 items-center justify-end">
                        <button type="button" disabled={i === 0} onClick={() => muta(i, -1)} aria-label={`Mută „${q.text}” mai sus`} className="flex h-11 w-11 items-center justify-center text-ink-muted hover:text-gold disabled:opacity-30">
                          <ChevronIcon className="h-3 w-3 -rotate-90" />
                        </button>
                        <button type="button" disabled={i === data.intrebari.length - 1} onClick={() => muta(i, 1)} aria-label={`Mută „${q.text}” mai jos`} className="flex h-11 w-11 items-center justify-center text-ink-muted hover:text-gold disabled:opacity-30">
                          <ChevronIcon className="h-3 w-3 rotate-90" />
                        </button>
                        <Buton onClick={() => setEditata(q.id)}>Editează</Buton>
                        <button type="button" onClick={() => sterge(q)} aria-label={`Șterge „${q.text}”`} className="flex h-11 w-11 items-center justify-center text-ink-muted hover:text-coral">
                          <TrashIcon className="h-4 w-4" />
                        </button>
                      </span>
                    )}
                  </li>
                ),
              )}
              {SISTEM.map((x) => (
                <li key={x.text} className="flex items-start gap-3 bg-canvas px-3 py-2" title="Întrebare de sistem">
                  <LockIcon className="mt-1 h-3.5 w-3.5 shrink-0 text-ink-muted" />
                  <span className="min-w-0">
                    <span className="block text-sm text-ink">{x.text}</span>
                    <span className="block text-xs text-ink-muted">Întrebare de sistem: {x.despre}</span>
                  </span>
                </li>
              ))}
            </ol>
          )}
          {data.editabil && !previzualizare && (
            editata === 'noua' ? (
              <EditorIntrebare
                q={{ tip: 'text', text: '', obligatorie: false, optiuni: [] }}
                onRenunta={() => setEditata(null)}
                onSalveaza={(f) => trimite(api.post<Intrebari>(`${URL_ADMIN}/campanie/${cid}/intrebari`, f))}
              />
            ) : (
              <Buton varianta="primar" onClick={() => setEditata('noua')}>
                + Adaugă o întrebare
              </Buton>
            )
          )}
        </div>
      </Sectiune>
    </>
  )
}
