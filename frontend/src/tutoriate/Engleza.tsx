import { useRef, useState } from 'react'
import { api } from '../lib/http'
import { Buton, EroareCamp, Mesaj } from '../components/ui'
import { UploadIcon } from '../components/icons'
import { URL_PUBLIC, type Certificat } from './api'

/* Pentru studenții de la INFO din anii 2–3 (INFO-EN are tutoriatele la comun cu INFO):
   „Sunt dispus să țin tutoriatul și în engleză”; „da” cere certificatul de limbă engleză, nivel
   cel puțin B2 (PDF, JPEG sau PNG, cel mult 5 MB), încărcat imediat și cerut la trimitere. Fișierul
   se alege cu un buton al site-ului (#58); câmpul nativ e ascuns, dar rămâne în formular. */

const bifa = 'mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-accent)]'
const MARIME_MAX = 5 * 1024 * 1024

export function Engleza({
  preda,
  onPreda,
  certificat,
  onCertificat,
  dezactivat,
  eroareCertificat,
}: {
  preda: boolean
  onPreda: (v: boolean) => void
  certificat: Certificat | null
  onCertificat: (c: Certificat) => void
  dezactivat?: boolean
  /* „Încarcă certificatul…”, după o trimitere fără certificat (#60) */
  eroareCertificat?: string | null
}) {
  const [lucreaza, setLucreaza] = useState(false)
  const [eroare, setEroare] = useState<string | null>(null)
  const fisierRef = useRef<HTMLInputElement>(null)

  const incarca = async (fisier: File | undefined) => {
    if (!fisier) return
    if (fisier.size > MARIME_MAX) {
      setEroare('Certificatul e prea mare (cel mult 5 MB).')
      return
    }
    setLucreaza(true)
    setEroare(null)
    try {
      const d = new FormData()
      d.append('fisier', fisier)
      onCertificat(await api.form<Certificat>(`${URL_PUBLIC}/aplica/certificat`, d))
    } catch (e) {
      setEroare((e as Error).message)
    } finally {
      setLucreaza(false)
    }
  }

  return (
    <div className="space-y-3">
      <label className="flex min-h-9 items-start gap-2 text-sm text-ink">
        <input type="checkbox" className={bifa} disabled={dezactivat} checked={preda} onChange={(e) => onPreda(e.target.checked)} />
        <span>
          Sunt dispus să țin tutoriatul și în engleză
          <span className="block text-xs text-ink-muted">Studenții de la Informatică în engleză vin la aceleași tutoriate. Dacă bifezi, încarcă un certificat de nivel cel puțin B2.</span>
        </span>
      </label>
      {preda && (
        <div className="space-y-2 pl-6">
          <p className="text-xs font-semibold text-ink">Certificat de limbă engleză, nivel cel puțin B2 (obligatoriu)</p>
          {certificat && (
            <p className="text-sm text-ink">
              Încărcat:{' '}
              <a href={`${URL_PUBLIC}/aplica/certificat`} className="font-semibold text-accent underline">
                {certificat.nume}
              </a>
            </p>
          )}
          <input
            ref={fisierRef}
            type="file"
            accept="application/pdf,image/jpeg,image/png"
            className="sr-only"
            tabIndex={-1}
            aria-hidden
            disabled={dezactivat || lucreaza}
            onChange={(e) => {
              void incarca(e.target.files?.[0])
              e.target.value = ''
            }}
          />
          <Buton
            varianta={certificat ? 'secundar' : 'primar'}
            className="cursor-pointer"
            disabled={dezactivat || lucreaza}
            aria-label={certificat ? 'Înlocuiește certificatul de limbă engleză' : 'Alege certificatul de limbă engleză'}
            onClick={() => fisierRef.current?.click()}
          >
            <UploadIcon className="h-4 w-4" />
            {lucreaza ? 'Se încarcă…' : certificat ? 'Înlocuiește certificatul' : 'Alege certificatul'}
          </Buton>
          {eroareCertificat && <EroareCamp>{eroareCertificat}</EroareCamp>}
          <p className="text-xs text-ink-muted">PDF, JPEG sau PNG, cel mult 5 MB. {certificat ? 'Un fișier nou îl înlocuiește.' : ''}</p>
          {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
        </div>
      )}
    </div>
  )
}
