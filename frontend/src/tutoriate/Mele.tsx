import { useState } from 'react'
import { api, useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import type { UserInfo } from '../lib/api'
import { Buton, Camp, INPUT, Mesaj, Pagina, SeIncarca, Sectiune } from '../components/ui'
import { ZILE_AFISARE } from '../orar/api'
import { AnunturiTutoriat } from './AnunturiTutoriat'
import { ExceptiiTutoriat } from './ExceptiiTutoriat'
import { URL_PUBLIC, type TutoriatMeu, type TutoriateleMele } from './api'

/* /tutoriate/mele: pentru tutori. Programul fiecărui tutoriat, următoarea ședință și editarea
   rapidă a linkurilor (WhatsApp, GitHub) și a descrierii. */

const TITLU = 'Tutoriatele mele'
const cand = (iso: string) =>
  new Date(iso).toLocaleString('ro-RO', { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })

function Editare({ t, onSalvat }: { t: TutoriatMeu; onSalvat: (t: TutoriatMeu) => void }) {
  const [wa, setWa] = useState(t.link_whatsapp ?? '')
  const [gh, setGh] = useState(t.link_github ?? '')
  const [desc, setDesc] = useState(t.descriere ?? '')
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const [lucreaza, setLucreaza] = useState(false)

  const salveaza = async () => {
    setLucreaza(true)
    try {
      onSalvat(await api.put<TutoriatMeu>(`${URL_PUBLIC}/${t.id}`, { link_whatsapp: wa, link_github: gh, descriere: desc }))
      setMesaj({ ton: 'ok', text: 'Salvat.' })
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    } finally {
      setLucreaza(false)
    }
  }

  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Camp eticheta="Grupul de WhatsApp">
          <input className={INPUT} type="url" inputMode="url" placeholder="https://chat.whatsapp.com/…" value={wa} onChange={(e) => setWa(e.target.value)} />
        </Camp>
        <Camp eticheta="Materialele pe GitHub">
          <input className={INPUT} type="url" inputMode="url" placeholder="https://github.com/…" value={gh} onChange={(e) => setGh(e.target.value)} />
        </Camp>
      </div>
      <Camp eticheta="Descriere (opțional)">
        <textarea className={`${INPUT} min-h-20`} maxLength={4000} value={desc} onChange={(e) => setDesc(e.target.value)} />
      </Camp>
      <div className="flex flex-wrap items-center gap-3">
        <Buton varianta="primar" disabled={lucreaza} onClick={() => void salveaza()}>
          Salvează
        </Buton>
        {mesaj && <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>}
      </div>
    </div>
  )
}

function Tutoriat({ t, onSchimbat, reincarca }: { t: TutoriatMeu; onSchimbat: (t: TutoriatMeu) => void; reincarca: () => void }) {
  return (
    <Sectiune titlu={`${t.materie} · ${t.specializare} ${t.serii.join(', ')}`}>
      <div className="space-y-4">
        <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
          <dt className="text-ink-muted">Program</dt>
          <dd className="text-ink">
            {ZILE_AFISARE[t.zi] ?? t.zi}, {t.inceput}–{t.sfarsit}
            {t.sala && `, sala ${t.sala}`}
          </dd>
          <dt className="text-ink-muted">Următoarea ședință</dt>
          <dd className="text-ink">{t.urmatoarea_sedinta ? cand(t.urmatoarea_sedinta) : 'nu mai sunt ședințe în semestrul acesta'}</dd>
          {t.tutori.length > 1 && (
            <>
              <dt className="text-ink-muted">Împreună cu</dt>
              <dd className="text-ink">{t.tutori.join(', ')}</dd>
            </>
          )}
        </dl>
        <Editare t={t} onSalvat={onSchimbat} />
        <AnunturiTutoriat id={t.id} anunturi={t.anunturi} onSchimbat={reincarca} />
        <ExceptiiTutoriat id={t.id} exceptii={t.toate_exceptiile} onSchimbat={reincarca} />
      </div>
    </Sectiune>
  )
}

export function Mele({ user, loading }: { user: UserInfo | null; loading: boolean }) {
  const eTutor = !!user && user.tutoriate_tinute.length > 0
  const { data, setData, eroare, reincarca } = useApi<TutoriateleMele>(eTutor ? `${URL_PUBLIC}/mele` : null)

  const inapoi = <a href={linkRuta('tutoriate')} className="hover:text-ink">← Tutoriate</a>
  if (loading) return <Pagina eticheta={inapoi} titlu={TITLU}><SeIncarca /></Pagina>
  if (!eTutor) {
    return (
      <Pagina eticheta={inapoi} titlu={TITLU}>
        <Mesaj ton="info">{user ? 'Pagina e pentru tutori: nu ții niciun tutoriat în semestrul acesta.' : 'Conectează-te ca să-ți vezi tutoriatele.'}</Mesaj>
      </Pagina>
    )
  }
  const inlocuieste = (t: TutoriatMeu) => setData({ tutoriate: (data?.tutoriate ?? []).map((x) => (x.id === t.id ? t : x)) })
  return (
    <Pagina eticheta={inapoi} titlu={TITLU} descriere="Programul tutoriatelor tale și linkurile pe care le văd studenții.">
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? <SeIncarca /> : data.tutoriate.map((t) => <Tutoriat key={t.id} t={t} onSchimbat={inlocuieste} reincarca={reincarca} />)}
    </Pagina>
  )
}
