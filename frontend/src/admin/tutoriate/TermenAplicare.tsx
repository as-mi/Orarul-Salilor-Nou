import { useState } from 'react'
import { api } from '../api'
import { Buton, Camp, INPUT, Mesaj } from '../ui'
import { URL_ADMIN, type StareCampanieDetaliu } from '../../tutoriate/api'
import { inputLocal, termenRo } from '../../tutoriate/termen'

/* Termenul-limită al aplicațiilor (#45): se stabilește la ciornă și se poate muta cât
   recrutarea e deschisă. După el, formularul se închide singur. */

export function TermenAplicare({ detaliu, onSalvat }: { detaliu: StareCampanieDetaliu; onSalvat: (d: StareCampanieDetaliu) => void }) {
  const c = detaliu.campanie
  const [valoare, setValoare] = useState(inputLocal(c.termen_aplicare))
  const [eroare, setEroare] = useState<string | null>(null)
  const [trimite, setTrimite] = useState(false)

  const salveaza = async (termen: string | null) => {
    setTrimite(true)
    try {
      const d = await api.put<StareCampanieDetaliu>(`${URL_ADMIN}/campanie/${c.id}/termen`, { termen })
      setValoare(inputLocal(d.campanie.termen_aplicare))
      setEroare(null)
      onSalvat(d)
    } catch (e) {
      setEroare((e as Error).message)
    } finally {
      setTrimite(false)
    }
  }

  const ales = valoare ? new Date(valoare) : null
  return (
    <div className="space-y-2">
      <h3 className="hud text-gold">Termenul-limită al aplicațiilor</h3>
      <p className="text-xs text-ink-muted">
        {c.termen_aplicare
          ? `Aplicațiile se închid pe ${termenRo(c.termen_aplicare)}; până atunci, prima pagină arată numărătoarea inversă.`
          : 'Fără termen, formularul rămâne deschis până închizi recrutarea de mână.'}
      </p>
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-0 flex-1 basis-56 sm:max-w-xs">
          <Camp eticheta="Data și ora">
            <input type="datetime-local" className={INPUT} value={valoare} onChange={(e) => setValoare(e.target.value)} />
          </Camp>
        </div>
        <Buton varianta="primar" disabled={trimite || !ales || Number.isNaN(ales.getTime())} onClick={() => ales && void salveaza(ales.toISOString())}>
          Salvează termenul
        </Buton>
        {c.termen_aplicare && (
          <Buton disabled={trimite} onClick={() => void salveaza(null)}>
            Șterge termenul
          </Buton>
        )}
      </div>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
    </div>
  )
}
