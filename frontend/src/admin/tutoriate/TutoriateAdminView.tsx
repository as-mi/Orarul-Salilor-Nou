import { useEffect, useState } from 'react'
import { anUniversitarAl, api, useApi } from '../api'
import { AdminPage, Buton, Camp, INPUT, Mesaj, SeIncarca } from '../ui'
import { STARI_CAMPANIE, URL_ADMIN, type Campanie, type Campanii } from '../../tutoriate/api'
import { Aplicatii } from './Aplicatii'
import { Selectie } from './Selectie'
import { Formular } from './Formular'
import { Planificare } from './Planificare'
import { Pozitii } from './Pozitii'
import { StareCampanie } from './StareCampanie'

/* Tutoriatele ASMI (permisiunea `tutoriate`): campania semestrului, de la recrutare la sesiune. */

type Tab = 'stare' | 'pozitii' | 'formular' | 'aplicatii' | 'selectie' | 'planificare'

const TABURI: { id: Tab; titlu: string }[] = [
  { id: 'stare', titlu: 'Stare' },
  { id: 'pozitii', titlu: 'Poziții' },
  { id: 'formular', titlu: 'Formular' },
  { id: 'aplicatii', titlu: 'Aplicații' },
  { id: 'selectie', titlu: 'Selecție' },
  { id: 'planificare', titlu: 'Planificare' },
]

function CampanieNoua({ onCreata, onInchide }: { onCreata: (c: Campanie) => void; onInchide?: () => void }) {
  const [an, setAn] = useState(anUniversitarAl())
  const [semestru, setSemestru] = useState('1')
  const [eroare, setEroare] = useState<string | null>(null)
  const [trimite, setTrimite] = useState(false)

  const creeaza = async () => {
    setTrimite(true)
    try {
      onCreata(await api.post<Campanie>(`${URL_ADMIN}/campanii`, { an_univ: an.trim(), semestru: Number(semestru) }))
    } catch (e) {
      setEroare((e as Error).message)
    } finally {
      setTrimite(false)
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-40">
          <Camp eticheta="Anul universitar">
            <input className={INPUT} value={an} onChange={(e) => setAn(e.target.value)} placeholder="2026-2027" />
          </Camp>
        </div>
        <div className="w-40">
          <Camp eticheta="Semestrul">
            <select className={INPUT} value={semestru} onChange={(e) => setSemestru(e.target.value)}>
              <option value="1">1</option>
              <option value="2">2</option>
            </select>
          </Camp>
        </div>
        <Buton varianta="primar" disabled={trimite} onClick={() => void creeaza()}>
          Creează campania
        </Buton>
        {onInchide && <Buton onClick={onInchide}>Renunță</Buton>}
      </div>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
    </div>
  )
}

export function TutoriateAdminView() {
  const { data, setData, eroare, reincarca } = useApi<Campanii>(`${URL_ADMIN}/campanii`)
  const [cid, setCid] = useState<number | null>(null)
  const [tab, setTab] = useState<Tab>('stare')
  const [campanieNoua, setCampanieNoua] = useState(false)

  useEffect(() => {
    if (cid === null && data?.campanii.length) setCid(data.campanii[0].id)
  }, [data, cid])

  const creata = (c: Campanie) => {
    setCampanieNoua(false)
    setCid(c.id)
    reincarca()
  }

  // după ștergere (#56): campania dispare imediat din listă și se alege prima rămasă
  const stearsa = () => {
    setData((d) => d && { campanii: d.campanii.filter((x) => x.id !== cid) })
    setCid(null)
    setTab('stare')
    reincarca()
  }

  return (
    <AdminPage
      lat
      titlu="Tutoriate"
      descriere="Campania de tutoriate a semestrului: pozițiile deschise, formularul de înscriere, selecția tutorilor, planificarea și publicarea."
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : data.campanii.length === 0 ? (
        <div className="space-y-4">
          <Mesaj ton="info">Nu există încă nicio campanie de tutoriate. Creează una pentru semestrul curent.</Mesaj>
          <CampanieNoua onCreata={creata} />
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-80 max-w-full">
              <Camp eticheta="Campania">
                <select className={INPUT} value={cid ?? ''} onChange={(e) => setCid(Number(e.target.value))}>
                  {data.campanii.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.an_univ}, semestrul {c.semestru} · {STARI_CAMPANIE[c.stare]}
                    </option>
                  ))}
                </select>
              </Camp>
            </div>
            {!campanieNoua && <Buton onClick={() => setCampanieNoua(true)}>+ Campanie nouă</Buton>}
          </div>
          {campanieNoua && <CampanieNoua onCreata={creata} onInchide={() => setCampanieNoua(false)} />}
          <div role="tablist" aria-label="Tutoriate" className="flex flex-wrap gap-2">
            {TABURI.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={tab === t.id}
                onClick={() => setTab(t.id)}
                className={`inline-flex min-h-11 items-center px-4 text-sm ${
                  tab === t.id
                    ? 'pixel-frame-flat bg-accent text-void [--px-c:var(--color-accent-strong)]'
                    : 'bg-surface-2 text-ink-muted hover:text-ink'
                }`}
              >
                {t.titlu}
              </button>
            ))}
          </div>
          {cid !== null && (
            <div key={cid} className="space-y-8">
              {tab === 'stare' && <StareCampanie key={cid} cid={cid} onSchimbat={reincarca} onSters={stearsa} />}
              {tab === 'pozitii' && <Pozitii cid={cid} onSchimbat={reincarca} />}
              {tab === 'formular' && <Formular cid={cid} />}
              {tab === 'aplicatii' && <Aplicatii cid={cid} onSchimbat={reincarca} />}
              {tab === 'selectie' && <Selectie key={cid} cid={cid} onSchimbat={reincarca} />}
              {tab === 'planificare' && <Planificare key={cid} cid={cid} onSchimbat={reincarca} />}
            </div>
          )}
        </>
      )}
    </AdminPage>
  )
}
