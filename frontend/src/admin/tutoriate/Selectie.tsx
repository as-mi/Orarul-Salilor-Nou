import { useEffect, useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import {
  STARI_APLICATIE, URL_ADMIN, oreRamase, type CandidatPozitie, type CandidatiPozitie, type Criterii, type Criteriu, type Pozitii,
  type StareAplicatie,
} from '../../tutoriate/api'
import { TON_STARE } from './Aplicatii'

/* Selecția tutorilor pe materie: ordinea criteriilor (primul decide, la egalitate următorul) și,
   pentru materia aleasă, candidații în ordinea lor, cu acceptare / respingere pe loc. Aceeași
   ordine o folosește planificarea: între candidații unei materii îi preferă pe primii. */

function CriteriiPanel({ cid, onSalvat }: { cid: number; onSalvat: () => void }) {
  const { data, setData, eroare } = useApi<Criterii>(`${URL_ADMIN}/campanie/${cid}/criterii`)
  const [ordine, setOrdine] = useState<Criteriu[]>([])
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  useEffect(() => setOrdine(data?.criterii ?? []), [data])

  const muta = (i: number, d: -1 | 1) => {
    const j = i + d
    if (j < 0 || j >= ordine.length) return
    const nou = [...ordine]
    ;[nou[i], nou[j]] = [nou[j], nou[i]]
    setOrdine(nou)
    setMesaj(null)
  }
  const schimbat = data !== null && ordine.map((c) => c.cheie).join() !== data.criterii.map((c) => c.cheie).join()
  const salveaza = async () => {
    try {
      const d = await api.put<Criterii>(`${URL_ADMIN}/campanie/${cid}/criterii`, { criterii: ordine.map((c) => c.cheie) })
      setData(d)
      setMesaj({ ton: 'ok', text: 'Ordinea criteriilor a fost salvată.' })
      onSalvat()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  return (
    <Sectiune titlu="Criteriile de selecție">
      <div className="space-y-3">
        <p className="text-sm text-ink-muted">
          Candidații unei materii se ordonează după primul criteriu; la egalitate decide următorul. Punctajul pentru motivație și recomandare îl dați în
          detaliul aplicației (tab-ul Aplicații) sau mai jos.
        </p>
        {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
        {!data ? (
          <SeIncarca />
        ) : (
          <ol className="space-y-1.5">
            {ordine.map((c, i) => (
              <li key={c.cheie} className="flex items-center gap-2 bg-canvas px-3 py-1 text-sm text-ink">
                <span className="w-5 shrink-0 text-ink-muted">{i + 1}.</span>
                <span className="min-w-0 flex-1">{c.eticheta}</span>
                <Buton disabled={i === 0} onClick={() => muta(i, -1)} aria-label={`Mută „${c.eticheta}” mai sus`}>
                  ↑
                </Buton>
                <Buton disabled={i === ordine.length - 1} onClick={() => muta(i, 1)} aria-label={`Mută „${c.eticheta}” mai jos`}>
                  ↓
                </Buton>
              </li>
            ))}
          </ol>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Buton varianta="primar" disabled={!schimbat} onClick={() => void salveaza()}>
            Salvează ordinea
          </Buton>
          {mesaj && <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>}
        </div>
      </div>
    </Sectiune>
  )
}

function Punctaj({ c, onSalvat }: { c: CandidatPozitie; onSalvat: () => void }) {
  const [v, setV] = useState(c.punctaj?.toString() ?? '')
  const [eroare, setEroare] = useState(false)
  const salveaza = async () => {
    const nou = v.trim() === '' ? null : Number(v)
    if (nou === c.punctaj) return
    if (nou !== null && (!Number.isInteger(nou) || nou < 1 || nou > 10)) return setEroare(true)
    try {
      await api.put(`${URL_ADMIN}/aplicatii/${c.id_aplicatie}/punctaj`, { punctaj: nou })
      setEroare(false)
      onSalvat()
    } catch {
      setEroare(true)
    }
  }
  return (
    <input
      type="number"
      min={1}
      max={10}
      step={1}
      className={`${INPUT} w-20`}
      value={v}
      aria-label={`Punctaj motivație și recomandare, ${c.nume}`}
      aria-invalid={eroare}
      title="Punctaj 1–10 pentru motivație și recomandare"
      onChange={(e) => setV(e.target.value)}
      onBlur={() => void salveaza()}
    />
  )
}

function Candidati({ id, onSchimbat }: { id: number; onSchimbat: () => void }) {
  const { data, eroare, reincarca } = useApi<CandidatiPozitie>(`${URL_ADMIN}/pozitii/${id}/candidati`)
  const [eroareStare, setEroareStare] = useState<string | null>(null)
  const decide = async (c: CandidatPozitie, stare: StareAplicatie) => {
    try {
      await api.put(`${URL_ADMIN}/aplicatii/${c.id_aplicatie}`, { stare })
      setEroareStare(null)
      reincarca()
      onSchimbat()
    } catch (e) {
      setEroareStare((e as Error).message)
    }
  }
  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!data) return <SeIncarca />
  const acceptati = data.candidati.filter((c) => c.stare === 'acceptat').length
  return (
    <div className="space-y-3">
      <p className="text-sm text-ink-muted">
        {data.candidati.length} {data.candidati.length === 1 ? 'candidat' : 'candidați'} · {acceptati} acceptați · {data.nr_tutoriate}{' '}
        {data.nr_tutoriate === 1 ? 'tutoriat' : 'tutoriate'} (până la 3 tutori fiecare). Ordine: {data.criterii.map((c) => c.eticheta.toLowerCase()).join(' → ')}.
      </p>
      {eroareStare && <Mesaj ton="eroare">{eroareStare}</Mesaj>}
      {data.candidati.length === 0 ? (
        <p className="text-sm text-ink-muted">Nimeni n-a aplicat încă la această materie.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[46rem] text-left text-sm">
            <thead className="text-xs text-ink-muted">
              <tr>
                <th className="py-2 pr-3">Loc</th>
                <th className="py-2 pr-3">Nume</th>
                <th className="py-2 pr-3">Nota (profesor)</th>
                <th className="py-2 pr-3" title="Câte ore de practică mai are de făcut candidatul, din maximul specializării și anului lui">
                  Ore practică rămase
                </th>
                <th className="py-2 pr-3">Materii</th>
                <th className="py-2 pr-3">Motivație</th>
                <th className="py-2 pr-3">Starea</th>
                <th className="py-2" />
              </tr>
            </thead>
            <tbody>
              {data.candidati.map((c) => (
                <tr key={c.id_aplicatie} className="border-t border-line align-middle">
                  <td className="py-2 pr-3 font-semibold text-ink">{c.rang}</td>
                  <td className="py-2 pr-3 text-ink">
                    {c.nume}
                    <span className="block text-xs text-ink-muted">{c.grupa ?? '—'}</span>
                  </td>
                  <td className="py-2 pr-3 text-ink">
                    {c.nota ?? '—'}
                    {c.profesor && <span className="block text-xs text-ink-muted">{c.profesor}</span>}
                  </td>
                  <td className="py-2 pr-3 text-ink">{oreRamase(c.ore_practica, c.ore_practica_maxime)}</td>
                  <td className="py-2 pr-3 text-ink">{c.nr_materii}</td>
                  <td className="py-2 pr-3">
                    <Punctaj key={`${c.id_aplicatie}-${c.punctaj}`} c={c} onSalvat={reincarca} />
                  </td>
                  <td className="py-2 pr-3">
                    <Insigna ton={TON_STARE[c.stare]}>{STARI_APLICATIE[c.stare]}</Insigna>
                    {!c.poate_fi_alocat && <span className="block text-xs text-coral">neeligibil</span>}
                  </td>
                  <td className="py-2">
                    <div className="flex gap-2">
                      <Buton disabled={c.stare === 'acceptat'} onClick={() => void decide(c, 'acceptat')}>
                        Acceptă
                      </Buton>
                      <Buton disabled={c.stare === 'respins'} onClick={() => void decide(c, 'respins')}>
                        Respinge
                      </Buton>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

export function Selectie({ cid, onSchimbat }: { cid: number; onSchimbat: () => void }) {
  const { data: pozitii } = useApi<Pozitii>(`${URL_ADMIN}/campanie/${cid}/pozitii`)
  const [id, setId] = useState<number | null>(null)
  const [versiune, setVersiune] = useState(0)
  return (
    <>
      <CriteriiPanel cid={cid} onSalvat={() => setVersiune((v) => v + 1)} />
      <Sectiune titlu="Candidații pe materie">
        <div className="space-y-4">
          <div className="max-w-md">
            <Camp eticheta="Materia">
              <select className={INPUT} value={id ?? ''} onChange={(e) => setId(Number(e.target.value) || null)}>
                <option value="">alege…</option>
                {pozitii?.pozitii.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.materie} ({p.specializare} {p.an_studiu})
                  </option>
                ))}
              </select>
            </Camp>
          </div>
          {id !== null && <Candidati key={`${id}-${versiune}`} id={id} onSchimbat={onSchimbat} />}
        </div>
      </Sectiune>
    </>
  )
}
