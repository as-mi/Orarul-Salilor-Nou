import { useState } from 'react'
import { api } from '../lib/http'
import { Buton, Camp, INPUT, Mesaj } from '../components/ui'
import { TrashIcon } from '../components/icons'
import { URL_PUBLIC, type Anunt } from './api'

/* Anunțurile unui tutoriat: tematică, schimbări, resurse. Doar text (React nu interpretează
   HTML-ul din el), cel mult 1000 de caractere; ultimul apare pe pagina publică. */

const MAX = 1000
const cand = (iso: string) => new Date(iso).toLocaleString('ro-RO', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })

export function AnunturiTutoriat({ id, anunturi, onSchimbat }: { id: number; anunturi: Anunt[]; onSchimbat: () => void }) {
  const [text, setText] = useState('')
  const [eroare, setEroare] = useState<string | null>(null)

  const publica = async () => {
    try {
      await api.post<Anunt>(`${URL_PUBLIC}/${id}/anunturi`, { text })
      setText('')
      setEroare(null)
      onSchimbat()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  const sterge = async (a: Anunt) => {
    if (!confirm('Ștergi anunțul?')) return
    try {
      await api.del(`${URL_PUBLIC}/${id}/anunturi/${a.id}`)
      onSchimbat()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  return (
    <div className="space-y-3">
      <h3 className="hud text-gold">Anunțuri</h3>
      <Camp eticheta={`Anunț nou (${text.length}/${MAX})`}>
        <textarea className={`${INPUT} min-h-20`} maxLength={MAX} value={text} onChange={(e) => setText(e.target.value)} />
      </Camp>
      <div className="flex flex-wrap items-center gap-3">
        <Buton varianta="primar" disabled={!text.trim()} onClick={() => void publica()}>
          Publică anunțul
        </Buton>
        {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      </div>
      {anunturi.length > 0 && (
        <ul className="space-y-1.5">
          {anunturi.map((a) => (
            <li key={a.id} className="flex items-start gap-2 bg-canvas px-3 py-2 text-sm">
              <div className="min-w-0 flex-1">
                <p className="whitespace-pre-line break-words text-ink">{a.text}</p>
                <p className="text-xs text-ink-muted">
                  {cand(a.creat_la)}
                  {a.autor && ` · ${a.autor}`}
                </p>
              </div>
              <button type="button" onClick={() => void sterge(a)} className="flex min-h-11 min-w-11 items-center justify-center text-ink-muted hover:text-coral" aria-label="Șterge anunțul">
                <TrashIcon className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
