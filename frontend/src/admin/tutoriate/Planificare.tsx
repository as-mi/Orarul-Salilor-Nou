import { useEffect, useState } from 'react'
import { api, ApiError, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { interval } from '../../tutoriate/GrilaDisponibilitate'
import {
  URL_ADMIN, type AcoperireMaterie, type Publicare, type RezultatPublicare, type RezultatVerificare, type Rulare, type Sedinta,
  type SedintaFixata, type StareCampanieDetaliu, type Zi,
} from '../../tutoriate/api'
import { GrilaPlanificare, NUME_ZI, SLOTURI, ZILE, cheieTutoriat, grupeaza } from './GrilaPlanificare'

/* Planificarea: pornește o rulare (asincronă, cu progres), arată tutoriatele propuse pe grila
   săptămânii (1–3 tutori fiecare, cu sala necesară), cu conflictele și acoperirea pe materie; un
   tutoriat se poate muta (și pe una dintre variantele lui de rezervă) sau fixa, cu verificare
   instantă; „Re-rulează” păstrează ce e fixat, iar „Publică” scrie tutoriatele campaniei. */

const IN_LUCRU = ['in_asteptare', 'ruleaza']
const bifa = 'h-4 w-4 accent-[var(--color-accent)]'

const simpla = (s: Sedinta): SedintaFixata => ({ id_pozitie: s.id_pozitie, id_tutor: s.id_tutor, zi: s.zi, slot: s.slot })

function Acoperire({ lista }: { lista: AcoperireMaterie[] }) {
  return (
    <ul className="space-y-1.5">
      {lista.map((a) => (
        <li key={a.id_pozitie} className="flex flex-wrap items-center gap-2 bg-canvas px-3 py-2 text-sm">
          <span className="min-w-0 flex-1 text-ink">
            {a.materie} <span className="text-xs text-ink-muted">· {a.nr_tutoriate} tutoriate</span>
          </span>
          <Insigna ton={a.de_gestionat ? 'eroare' : 'ok'}>
            {a.procent}%<span className="sr-only">{a.de_gestionat ? ', de gestionat manual' : ', toți studenții'}</span>
          </Insigna>
        </li>
      ))}
    </ul>
  )
}

/* Materiile la care nu toți studenții pot ajunge la un tutoriat: le rezolvă de mână
   responsabilii / membrii CD-DD (alt slot, un tutoriat în plus, o excepție). */
function DeGestionat({ lista }: { lista: AcoperireMaterie[] }) {
  if (lista.length === 0) return <Mesaj ton="ok">Toți studenții pot ajunge la cel puțin un tutoriat.</Mesaj>
  return (
    <ul className="space-y-1.5">
      {lista.map((a) => (
        <li key={a.id_pozitie} className="bg-canvas px-3 py-2 text-sm">
          <span className="font-semibold text-ink">{a.materie}</span>
          <span className="block text-xs text-ink-muted">
            {a.motiv === 'fără candidați' ? 'Niciun tutor acceptat. ' : ''}
            Grupe fără tutoriat: {a.grupe_neacoperite.join(', ') || '—'}
          </span>
        </li>
      ))}
    </ul>
  )
}

export function Planificare({ cid, onSchimbat }: { cid: number; onSchimbat: () => void }) {
  const { data: detaliu, reincarca: reincarcaDetaliu } = useApi<StareCampanieDetaliu>(`${URL_ADMIN}/campanie/${cid}`)
  const { data: ultima, setData: setRulare, eroare, seIncarca } = useApi<Rulare | null>(`${URL_ADMIN}/campanie/${cid}/planificare`)
  const [limita, setLimita] = useState(60)
  const [sedinte, setSedinte] = useState<Sedinta[]>([])
  const [verificare, setVerificare] = useState<RezultatVerificare | null>(null)
  const [aleasa, setAleasa] = useState<string | null>(null)
  const [confirmGestionat, setConfirmGestionat] = useState(false)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare' | 'avertisment'; text: string } | null>(null)
  const rulare = ultima ?? null
  const ruleaza = !!rulare && IN_LUCRU.includes(rulare.stare)

  // progresul: citit la 2 secunde cât rularea e în coadă sau în desfășurare
  useEffect(() => {
    if (!rulare || !IN_LUCRU.includes(rulare.stare)) return
    let activ = true
    const t = setInterval(() => {
      api.get<Rulare>(`${URL_ADMIN}/planificare/${rulare.id}`).then((r) => activ && setRulare(r)).catch(() => undefined)
    }, 2000)
    return () => {
      activ = false
      clearInterval(t)
    }
  }, [rulare, setRulare])

  // ședințele de lucru pornesc de la rezultatul ultimei rulări
  useEffect(() => {
    if (rulare?.rezultat) {
      setVerificare({ conflicte: [], acoperire: rulare.rezultat.acoperire, tutoriate: rulare.rezultat.tutoriate ?? [], de_confirmat: [] })
      setAleasa(null)
      // verificarea completă: conflictele și ce trebuie confirmat la publicare
      void verifica(rulare.rezultat.sedinte)
    }
  }, [rulare?.id, rulare?.rezultat])

  const verifica = async (lista: Sedinta[]) => {
    setSedinte(lista)
    setConfirmGestionat(false)
    try {
      setVerificare(await api.post<RezultatVerificare>(`${URL_ADMIN}/campanie/${cid}/verifica`, { sedinte: lista.map(simpla) }))
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const porneste = async (confirmat = false) => {
    const fixate = sedinte.filter((s) => s.fixata).map(simpla)
    try {
      setRulare(await api.post<Rulare>(`${URL_ADMIN}/planificare`, { id_campanie: cid, limita_secunde: limita, fixate, confirmat }))
      setMesaj(null)
    } catch (e) {
      const text = (e as Error).message
      if (e instanceof ApiError && e.status === 422 && text.includes('confirmă explicit') && confirm(`${text}\n\nPornești totuși planificarea?`)) {
        return porneste(true)
      }
      setMesaj({ ton: 'eroare', text })
    }
  }

  const exporta = async () => {
    try {
      const nume = await api.descarca(`${URL_ADMIN}/campanie/${cid}/export`, { sedinte: sedinte.map(simpla) }, 'tutoriate.xlsx')
      setMesaj({ ton: 'ok', text: `Am descărcat ${nume}. Se deschide în Excel sau, încărcat în Google Drive, cu Google Sheets.` })
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const publica = async () => {
    if (!confirm('Publici planificarea? Tutoriatele campaniei sunt înlocuite, iar campania devine activă.')) return
    try {
      const corp: Publicare = { sedinte: sedinte.map(simpla), confirm_de_gestionat: confirmGestionat }
      const r = await api.post<RezultatPublicare>(`${URL_ADMIN}/campanie/${cid}/publica`, corp)
      setMesaj({ ton: 'ok', text: `Au fost publicate ${r.publicate} tutoriate.` })
      reincarcaDetaliu()
      onSchimbat()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!detaliu || (seIncarca && ultima === null)) return <SeIncarca />
  const stare = detaliu.campanie.stare
  // rularea doar în selecție; publicarea (și re-publicarea) și cât campania e activă
  const poatePlanifica = stare === 'selectie_si_planificare'
  const poatePublica = poatePlanifica || stare === 'activ'
  const tutoriate = grupeaza(sedinte, verificare?.tutoriate ?? [])
  const t = tutoriate.find((x) => x.cheie === aleasa) ?? null
  const conflicte = verificare?.conflicte ?? []
  const deGestionat = (verificare?.acoperire ?? []).filter((a) => a.de_gestionat)
  const deConfirmat = verificare?.de_confirmat ?? []
  // tot tutoriatul se mută: toate ședințele lui (toți tutorii)
  const muta = (zi: Zi, slot: number) =>
    t && void verifica(sedinte.map((x) => (cheieTutoriat(x) === t.cheie ? { ...x, zi, slot } : x))).then(() => setAleasa(cheieTutoriat({ ...t, zi, slot })))
  const fixeaza = () => t && setSedinte(sedinte.map((x) => (cheieTutoriat(x) === t.cheie ? { ...x, fixata: !t.fixat } : x)))

  return (
    <>
      <Sectiune titlu="Rulează planificarea">
        <div className="space-y-3">
          {!poatePlanifica && <Mesaj ton="info">Planificarea se rulează în etapa „Selecție și planificare”.</Mesaj>}
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-40">
              <Camp eticheta="Limita de timp (s)">
                <input type="number" min={5} max={600} className={INPUT} value={limita} onChange={(e) => setLimita(Number(e.target.value))} />
              </Camp>
            </div>
            <Buton varianta="primar" disabled={!poatePlanifica || ruleaza} onClick={() => void porneste()}>
              {rulare?.rezultat ? 'Re-rulează (păstrează ce e fixat)' : 'Pornește planificarea'}
            </Buton>
            {ruleaza && rulare && (
              <Buton
                varianta="pericol"
                onClick={() =>
                  void api
                    .post<Rulare>(`${URL_ADMIN}/planificare/${rulare.id}/anuleaza`)
                    .then(setRulare)
                    .catch((e: Error) => setMesaj({ ton: 'eroare', text: e.message }))
                }
              >
                Anulează
              </Buton>
            )}
          </div>
          {rulare && (
            <div className="space-y-1">
              <div className="flex justify-between text-xs text-ink-muted">
                <span>{rulare.mesaj ?? rulare.stare}</span>
                <span className="font-mono">{rulare.progres}%</span>
              </div>
              <div className="h-2 bg-canvas" role="progressbar" aria-valuenow={rulare.progres} aria-valuemin={0} aria-valuemax={100} aria-label="Progresul planificării">
                <div className="h-2 bg-accent" style={{ width: `${rulare.progres}%` }} />
              </div>
            </div>
          )}
          {rulare?.rezultat && !rulare.rezultat.fezabil && <Mesaj ton="avertisment">{rulare.rezultat.mesaj}</Mesaj>}
          {mesaj && <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>}
        </div>
      </Sectiune>

      {sedinte.length > 0 && (
        <>
          <Sectiune titlu={`Tutoriatele propuse · ${tutoriate.length}`}>
            <div className="space-y-4">
              <p className="text-sm text-ink-muted">
                Apasă pe un tutoriat ca să-l muți, să-l fixezi sau să-i vezi variantele de rezervă. Roșu = conflict. Sălile nu se alocă: le stabilește comisia de orare.
              </p>
              <GrilaPlanificare tutoriate={tutoriate} conflicte={conflicte} ales={aleasa} onAlege={(k) => setAleasa(aleasa === k ? null : k)} />
              {t && (
                <div className="flex flex-wrap items-end gap-3 bg-canvas p-3">
                  <div className="min-w-0 basis-full text-sm text-ink">
                    <span className="font-semibold">{t.materie}</span> · {t.sedinte.map((x) => x.tutor).join(', ')} ·{' '}
                    {t.tip_sala === 'laborator' ? 'laborator' : 'sală de seminar'}
                  </div>
                  <div className="w-36">
                    <Camp eticheta="Ziua">
                      <select className={INPUT} value={t.zi} onChange={(e) => muta(e.target.value as Zi, t.slot)}>
                        {ZILE.map((z) => (
                          <option key={z} value={z}>
                            {NUME_ZI[z]}
                          </option>
                        ))}
                      </select>
                    </Camp>
                  </div>
                  <div className="w-36">
                    <Camp eticheta="Ora">
                      <select className={INPUT} value={t.slot} onChange={(e) => muta(t.zi, Number(e.target.value))}>
                        {SLOTURI.map((x) => (
                          <option key={x} value={x}>
                            {interval(x)}
                          </option>
                        ))}
                      </select>
                    </Camp>
                  </div>
                  <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
                    <input type="checkbox" className={bifa} checked={t.fixat} onChange={fixeaza} />
                    Fixat (rămâne la re-rulare)
                  </label>
                  <div className="basis-full space-y-1.5">
                    <div className="text-xs font-semibold text-ink">Variante de rezervă</div>
                    {t.rezerve.length === 0 ? (
                      <p className="text-xs text-ink-muted">Niciun alt slot în care să poată toți tutorii și să existe o sală liberă.</p>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        {t.rezerve.map((v) => (
                          <Buton key={`${v.zi}-${v.slot}`} varianta={v.grupe_pierdute.length ? 'secundar' : 'primar'} onClick={() => muta(v.zi, v.slot)}>
                            Mută aici: {NUME_ZI[v.zi]} {interval(v.slot)}
                            {v.grupe_pierdute.length > 0 && ` (fără ${v.grupe_pierdute.join(', ')})`}
                          </Buton>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}
              {conflicte.length > 0 && (
                <Mesaj ton="eroare">
                  <ul className="list-inside list-disc">
                    {[...new Set(conflicte.map((c) => c.motiv))].map((m) => (
                      <li key={m}>{m}</li>
                    ))}
                  </ul>
                </Mesaj>
              )}
            </div>
          </Sectiune>
          <Sectiune titlu={`De gestionat manual${deGestionat.length ? ` · ${deGestionat.length}` : ''}`}>
            <div className="space-y-3">
              <p className="text-sm text-ink-muted">
                Ținta e ca toți studenții să poată ajunge la cel puțin un tutoriat. Unde nu se poate, materia rămâne aici pentru Responsabili / membrii CD-DD.
              </p>
              <DeGestionat lista={deGestionat} />
            </div>
          </Sectiune>
          <Sectiune titlu="Acoperirea pe materie">
            <div className="space-y-4">
              <Acoperire lista={verificare?.acoperire ?? []} />
              {deConfirmat.length > 0 && (
                <Mesaj ton="avertisment">
                  <span className="block">Materii care nu ating ținta (rămân de gestionat manual):</span>
                  <ul className="list-inside list-disc">
                    {deConfirmat.map((m) => (
                      <li key={m}>{m}</li>
                    ))}
                  </ul>
                  <label className="mt-2 flex min-h-11 items-center gap-2 text-sm text-ink">
                    <input type="checkbox" className={bifa} checked={confirmGestionat} onChange={(e) => setConfirmGestionat(e.target.checked)} />
                    Confirm că e în regulă așa: public și materiile de mai sus (confirmarea rămâne înregistrată)
                  </label>
                </Mesaj>
              )}
              <div className="flex flex-wrap gap-3">
                <Buton
                  varianta="primar"
                  disabled={!poatePublica || ruleaza || conflicte.length > 0 || (deConfirmat.length > 0 && !confirmGestionat)}
                  onClick={() => void publica()}
                >
                  Publică tutoriatele
                </Buton>
                <Buton varianta="secundar" onClick={() => void exporta()}>
                  Exportă în Excel / Google Sheets
                </Buton>
              </div>
            </div>
          </Sectiune>
        </>
      )}
    </>
  )
}
