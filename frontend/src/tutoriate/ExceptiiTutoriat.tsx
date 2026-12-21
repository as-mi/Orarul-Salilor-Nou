import { useState } from 'react'
import { api, useApi } from '../lib/http'
import { Buton, Camp, INPUT, Insigna, Mesaj } from '../components/ui'
import { TrashIcon } from '../components/icons'
import { URL_PUBLIC, type Exceptie, type FelExceptie } from './api'

/* Anularea sau mutarea punctuală a unei ședințe, cu motiv; lista schimbărilor deja făcute. */

type Sali = { sali: { slug: string; nume: string }[] }

// data de azi în ora locală (toISOString ar da ziua de ieri după miezul nopții, ora României)
const azi = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const zi = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('ro-RO', { weekday: 'long', day: 'numeric', month: 'long' })
const ORE = Array.from({ length: 13 }, (_, i) => `${String(i + 8).padStart(2, '0')}:00`)

function Schimbare({ e, onSterge }: { e: Exceptie; onSterge: () => void }) {
  return (
    <li className="flex flex-wrap items-center gap-2 bg-canvas px-3 py-2 text-sm">
      <Insigna ton={e.fel === 'anulat' ? 'eroare' : 'avertisment'}>{e.fel}</Insigna>
      <span className="min-w-0 flex-1 text-ink">
        {zi(e.data)}
        {e.fel === 'mutat' && e.data_noua && ` → ${zi(e.data_noua)}, ${e.inceput_nou}–${e.sfarsit_nou}${e.sala_noua ? `, ${e.sala_noua}` : ''}`}
        <span className="text-ink-muted"> · {e.motiv}</span>
      </span>
      {e.data >= azi() && (
        <button type="button" onClick={onSterge} className="flex min-h-11 min-w-11 items-center justify-center text-ink-muted hover:text-coral" aria-label={`Șterge schimbarea din ${zi(e.data)}`}>
          <TrashIcon className="h-4 w-4" />
        </button>
      )}
    </li>
  )
}

export function ExceptiiTutoriat({ id, exceptii, onSchimbat }: { id: number; exceptii: Exceptie[]; onSchimbat: () => void }) {
  const { data: sali } = useApi<Sali>('/api/orar/sali')
  const [data, setData] = useState('')
  const [fel, setFel] = useState<FelExceptie>('anulat')
  const [dataNoua, setDataNoua] = useState('')
  const [inceput, setInceput] = useState('16:00')
  const [sfarsit, setSfarsit] = useState('18:00')
  const [sala, setSala] = useState('')
  const [motiv, setMotiv] = useState('')
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)

  const trimite = async () => {
    const corp = fel === 'anulat'
      ? { data, fel, motiv }
      : { data, fel, motiv, data_noua: dataNoua, inceput_nou: inceput, sfarsit_nou: sfarsit, sala_slug: sala || null }
    try {
      await api.post<Exceptie>(`${URL_PUBLIC}/${id}/exceptii`, corp)
      setMesaj({ ton: 'ok', text: fel === 'anulat' ? 'Ședința a fost anulată.' : 'Ședința a fost mutată.' })
      setData('')
      setMotiv('')
      onSchimbat()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const sterge = async (e: Exceptie) => {
    try {
      await api.del(`${URL_PUBLIC}/${id}/exceptii/${e.id}`)
      onSchimbat()
    } catch (err) {
      setMesaj({ ton: 'eroare', text: (err as Error).message })
    }
  }

  const complet = !!data && !!motiv.trim() && (fel === 'anulat' || (!!dataNoua && sfarsit > inceput))
  return (
    <div className="space-y-3">
      <h3 className="hud text-gold">Anulează sau mută o ședință</h3>
      {exceptii.length > 0 && (
        <ul className="space-y-1.5">
          {exceptii.map((e) => (
            <Schimbare key={e.id} e={e} onSterge={() => void sterge(e)} />
          ))}
        </ul>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <Camp eticheta="Data ședinței">
          <input type="date" className={INPUT} min={azi()} value={data} onChange={(e) => setData(e.target.value)} />
        </Camp>
        <Camp eticheta="Ce se întâmplă">
          <select className={INPUT} value={fel} onChange={(e) => setFel(e.target.value as FelExceptie)}>
            <option value="anulat">Se anulează</option>
            <option value="mutat">Se mută</option>
          </select>
        </Camp>
        {fel === 'mutat' && (
          <>
            <Camp eticheta="Data nouă">
              <input type="date" className={INPUT} min={azi()} value={dataNoua} onChange={(e) => setDataNoua(e.target.value)} />
            </Camp>
            <Camp eticheta="Sala nouă (opțional)">
              <select className={INPUT} value={sala} onChange={(e) => setSala(e.target.value)}>
                <option value="">aceeași sală</option>
                {(sali?.sali ?? []).map((s) => (
                  <option key={s.slug} value={s.slug}>
                    {s.nume}
                  </option>
                ))}
              </select>
            </Camp>
            <Camp eticheta="De la">
              <select className={INPUT} value={inceput} onChange={(e) => setInceput(e.target.value)}>
                {ORE.slice(0, -1).map((o) => <option key={o}>{o}</option>)}
              </select>
            </Camp>
            <Camp eticheta="Până la">
              <select className={INPUT} value={sfarsit} onChange={(e) => setSfarsit(e.target.value)}>
                {ORE.slice(1).map((o) => <option key={o}>{o}</option>)}
              </select>
            </Camp>
          </>
        )}
      </div>
      <Camp eticheta="Motivul (îl văd studenții)">
        <input className={INPUT} maxLength={500} value={motiv} onChange={(e) => setMotiv(e.target.value)} />
      </Camp>
      <div className="flex flex-wrap items-center gap-3">
        <Buton varianta={fel === 'anulat' ? 'pericol' : 'primar'} disabled={!complet} onClick={() => void trimite()}>
          {fel === 'anulat' ? 'Anulează ședința' : 'Mută ședința'}
        </Buton>
        {mesaj && <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>}
      </div>
    </div>
  )
}
