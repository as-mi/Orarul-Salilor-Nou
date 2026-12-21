import { useState } from 'react'
import { api, dataOraRo, useApi } from '../api'
import { Buton, Camp, Cifra, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { CheckIcon } from '../../components/icons'
import { STARI_CAMPANIE, URL_ADMIN, type Praguri, type StareCampanie as Stare, type StareCampanieDetaliu } from '../../tutoriate/api'

/* Starea campaniei: unde e, ce mai e de făcut și în ce stări poate trece (cu confirmare). */

const ORDINE: Stare[] = ['draft', 'recrutare_deschisa', 'selectie_si_planificare', 'activ', 'sesiune_incheiata']

const ACTIUNI: Record<Stare, string> = {
  draft: 'Înapoi la ciornă',
  recrutare_deschisa: 'Deschide recrutarea',
  selectie_si_planificare: 'Treci la selecție și planificare',
  activ: 'Activează campania',
  sesiune_incheiata: 'Încheie campania (sesiune)',
}

function PraguriForm({ cid, praguri, editabil, onSalvat }: { cid: number; praguri: Praguri; editabil: boolean; onSalvat: () => void }) {
  const [p, setP] = useState(praguri)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const salveaza = async () => {
    try {
      await api.put(`${URL_ADMIN}/campanie/${cid}`, { praguri: p })
      setMesaj({ ton: 'ok', text: 'Pragurile au fost salvate.' })
      onSalvat()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }
  const camp = (cheie: keyof Praguri, eticheta: string) => (
    <div className="w-36">
      <Camp eticheta={eticheta}>
        <input type="number" min={0} max={100} disabled={!editabil} className={INPUT} value={p[cheie]} onChange={(e) => setP({ ...p, [cheie]: Number(e.target.value) })} />
      </Camp>
    </div>
  )
  return (
    <Sectiune titlu="Pragurile de acoperire">
      <div className="space-y-3">
        <p className="text-sm text-ink-muted">
          Ce parte din studenții seriilor țintă trebuie să poată ajunge la măcar un tutoriat al materiei, după câte tutoriate are ea.
        </p>
        <div className="flex flex-wrap items-end gap-3">
          {camp('unu', '1 tutoriat (%)')}
          {camp('doi', '2 tutoriate (%)')}
          {camp('trei', '3 sau mai multe (%)')}
          {editabil && (
            <Buton varianta="primar" onClick={() => void salveaza()}>
              Salvează
            </Buton>
          )}
        </div>
        {mesaj && <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>}
      </div>
    </Sectiune>
  )
}

export function StareCampanie({ cid, onSchimbat }: { cid: number; onSchimbat: () => void }) {
  const { data, setData, eroare, reincarca } = useApi<StareCampanieDetaliu>(`${URL_ADMIN}/campanie/${cid}`)
  const [refuz, setRefuz] = useState<string | null>(null)
  const [trimite, setTrimite] = useState(false)

  const treci = async (stare: Stare) => {
    if (!confirm(`${ACTIUNI[stare]}? Campania trece în starea „${STARI_CAMPANIE[stare]}”.`)) return
    setTrimite(true)
    try {
      setData(await api.post<StareCampanieDetaliu>(`${URL_ADMIN}/campanie/${cid}/stare`, { stare }))
      setRefuz(null)
      onSchimbat()
    } catch (e) {
      setRefuz((e as Error).message)
    } finally {
      setTrimite(false)
    }
  }

  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!data) return <SeIncarca />
  const c = data.campanie
  const pas = ORDINE.indexOf(c.stare)

  return (
    <>
      <Sectiune titlu="Starea campaniei">
        <div className="space-y-5">
          <ol className="flex flex-wrap gap-2" aria-label="Etapele campaniei">
            {ORDINE.map((s, i) => (
              <li key={s} aria-current={s === c.stare ? 'step' : undefined}>
                <Insigna ton={s === c.stare ? 'avertisment' : i < pas ? 'ok' : 'info'}>
                  {i + 1}. {STARI_CAMPANIE[s]}
                </Insigna>
              </li>
            ))}
          </ol>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            <Cifra eticheta="poziții deschise" valoare={c.nr_pozitii} />
            <Cifra eticheta="aplicații" valoare={c.nr_aplicatii} />
            <Cifra eticheta="aplicații neevaluate" valoare={c.nr_aplicatii_noi} ton={c.nr_aplicatii_noi ? 'avertisment' : undefined} />
          </div>
          <div>
            <h3 className="hud mb-2 text-gold">Pașii rămași</h3>
            <ul className="space-y-1.5">
              {data.pasi.map((p) => (
                <li key={p.text} className="flex items-center gap-2 text-sm">
                  {p.facut ? <CheckIcon className="h-4 w-4 shrink-0 text-grass" /> : <span aria-hidden className="h-4 w-4 shrink-0 border-2 border-line" />}
                  <span className={p.facut ? 'text-ink-muted line-through' : 'text-ink'}>{p.text}</span>
                  <span className="sr-only">{p.facut ? '(făcut)' : '(de făcut)'}</span>
                </li>
              ))}
            </ul>
          </div>
          {refuz && <Mesaj ton="eroare">{refuz}</Mesaj>}
          {data.tranzitii.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {data.tranzitii.map((s) => (
                <Buton key={s} varianta={ORDINE.indexOf(s) > pas ? 'primar' : 'secundar'} disabled={trimite} onClick={() => void treci(s)}>
                  {ACTIUNI[s]}
                </Buton>
              ))}
            </div>
          ) : (
            c.stare !== 'sesiune_incheiata' && <p className="text-sm text-ink-muted">Completează pașii de mai sus ca să treci mai departe.</p>
          )}
          <p className="text-xs text-ink-muted">
            Creată de {c.creat_de}, {dataOraRo(c.creat_la)}.
          </p>
        </div>
      </Sectiune>
      <PraguriForm
        key={`${c.praguri.unu}-${c.praguri.doi}-${c.praguri.trei}`}
        cid={cid}
        praguri={c.praguri}
        editabil={c.stare !== 'activ' && c.stare !== 'sesiune_incheiata'}
        onSalvat={reincarca}
      />
    </>
  )
}
