import { useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Mesaj } from '../ui'
import { STARI_CAMPANIE, URL_ADMIN, type Campanii, type Intrebari } from '../../tutoriate/api'

/* „Importă formularul” (#55): copiază întrebările formularului unei alte campanii (de regulă ediția
   anterioară) în locul celor de acum. Copiile sunt independente: se editează fără să schimbe
   formularul sursă. Doar înainte de prima aplicație (altfel răspunsurile ar rămâne fără întrebări). */

export function ImportFormular({ cid, nrIntrebari, onImportat }: { cid: number; nrIntrebari: number; onImportat: (r: Intrebari) => void }) {
  const { data } = useApi<Campanii>(`${URL_ADMIN}/campanii`)
  const [sursa, setSursa] = useState<number | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const altele = (data?.campanii ?? []).filter((c) => c.id !== cid)
  if (altele.length === 0) return null
  // implicit, cea mai recentă altă campanie (lista vine de la cea mai nouă)
  const aleasa = sursa ?? altele[0].id

  const importa = async () => {
    const c = altele.find((x) => x.id === aleasa)
    const text = c ? `${c.an_univ}, semestrul ${c.semestru}` : 'campania aleasă'
    if (!confirm(`Înlocuiești ${nrIntrebari === 1 ? 'întrebarea de acum' : `cele ${nrIntrebari} întrebări de acum`} cu formularul din ${text}?`)) return
    try {
      onImportat(await api.post<Intrebari>(`${URL_ADMIN}/campanie/${cid}/intrebari/import`, { id_sursa: aleasa }))
      setEroare(null)
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  return (
    <div className="space-y-2 bg-canvas p-3">
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-80 max-w-full">
          <Camp eticheta="Importă formularul din">
            <select className={INPUT} value={aleasa} onChange={(e) => setSursa(Number(e.target.value))}>
              {altele.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.an_univ}, semestrul {c.semestru} · {STARI_CAMPANIE[c.stare]}
                </option>
              ))}
            </select>
          </Camp>
        </div>
        <Buton onClick={() => void importa()}>Importă formularul</Buton>
      </div>
      <p className="text-xs text-ink-muted">Întrebările de acum se înlocuiesc cu copii pe care le poți modifica.</p>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
    </div>
  )
}
