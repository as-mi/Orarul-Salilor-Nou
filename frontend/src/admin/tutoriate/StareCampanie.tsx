import { useState } from 'react'
import { api, dataOraRo, useApi } from '../api'
import { Buton, Cifra, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { CheckIcon } from '../../components/icons'
import { TermenAplicare } from './TermenAplicare'
import { StergeCampania } from './StergeCampania'
import { STARI_CAMPANIE, URL_ADMIN, type StareCampanie as Stare, type StareCampanieDetaliu } from '../../tutoriate/api'

/* Starea campaniei: unde e, ce mai e de făcut și în ce stări poate trece (cu confirmare); dedesubt,
   ștergerea campaniei (#56). */

const ORDINE: Stare[] = ['draft', 'recrutare_deschisa', 'selectie_si_planificare', 'activ', 'sesiune_incheiata']

const ACTIUNI: Record<Stare, string> = {
  draft: 'Înapoi la ciornă',
  recrutare_deschisa: 'Deschide recrutarea',
  selectie_si_planificare: 'Treci la selecție și planificare',
  activ: 'Activează campania',
  sesiune_incheiata: 'Încheie campania (sesiune)',
}

export function StareCampanie({ cid, onSchimbat, onSters }: { cid: number; onSchimbat: () => void; onSters: () => void }) {
  const { data, setData, eroare } = useApi<StareCampanieDetaliu>(`${URL_ADMIN}/campanie/${cid}`)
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
          {(c.stare === 'draft' || c.stare === 'recrutare_deschisa') && <TermenAplicare key={c.termen_aplicare ?? ''} detaliu={data} onSalvat={setData} />}
          {c.stare === 'recrutare_deschisa' && !c.accepta_aplicatii && (
            <Mesaj ton="avertisment">Termenul-limită a trecut: formularul nu mai primește aplicații. Treci la selecție sau mută termenul.</Mesaj>
          )}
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
          {c.confirmare_publicare && (
            <Mesaj ton="avertisment">
              Publicată cu {c.confirmare_publicare.materii.length} materii de gestionat manual, confirmat de {c.confirmare_publicare.de},{' '}
              {dataOraRo(c.confirmare_publicare.la)}: {c.confirmare_publicare.materii.join('; ')}.
            </Mesaj>
          )}
          <p className="text-xs text-ink-muted">
            Creată de {c.creat_de}, {dataOraRo(c.creat_la)}.
          </p>
        </div>
      </Sectiune>
      <StergeCampania campanie={c} onSters={onSters} />
    </>
  )
}
