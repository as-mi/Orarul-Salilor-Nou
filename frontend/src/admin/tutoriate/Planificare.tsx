import { useEffect, useState } from 'react'
import { api, ApiError, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { interval } from '../../tutoriate/GrilaDisponibilitate'
import { LockIcon } from '../../components/icons'
import {
  URL_ADMIN, type AcoperireMaterie, type Conflict, type RezultatPublicare, type RezultatVerificare, type Rulare, type Sedinta,
  type SedintaFixata, type StareCampanieDetaliu, type Zi,
} from '../../tutoriate/api'

/* Planificarea: pornește o rulare (asincronă, cu progres), arată ședințele propuse pe grila
   săptămânii, cu conflictele și acoperirea pe materie; o ședință se poate muta sau fixa (verificare
   instantă), „Re-rulează” păstrează ce e fixat, iar „Publică” scrie tutoriatele campaniei. */

const ZILE: Zi[] = ['Luni', 'Marti', 'Miercuri', 'Joi', 'Vineri']
const NUME_ZI: Record<Zi, string> = { Luni: 'Luni', Marti: 'Marți', Miercuri: 'Miercuri', Joi: 'Joi', Vineri: 'Vineri' }
const SLOTURI = [8, 10, 12, 14, 16, 18]
const IN_LUCRU = ['in_asteptare', 'ruleaza']
const bifa = 'h-4 w-4 accent-[var(--color-accent)]'

const cheie = (s: SedintaFixata) => `${s.id_pozitie}-${s.id_tutor}-${s.zi}-${s.slot}`
const simpla = (s: Sedinta): SedintaFixata => ({ id_pozitie: s.id_pozitie, id_tutor: s.id_tutor, zi: s.zi, slot: s.slot })

function Acoperire({ lista }: { lista: AcoperireMaterie[] }) {
  return (
    <ul className="space-y-1.5">
      {lista.map((a) => (
        <li key={a.id_pozitie} className="flex flex-wrap items-center gap-2 bg-canvas px-3 py-2 text-sm">
          <span className="min-w-0 flex-1 text-ink">
            {a.materie} <span className="text-xs text-ink-muted">· {a.nr_tutoriate} tutoriate · prag {a.prag}%</span>
          </span>
          <Insigna ton={a.sub_prag ? 'eroare' : 'ok'}>
            {a.procent}%<span className="sr-only">{a.sub_prag ? ', sub prag' : ', peste prag'}</span>
          </Insigna>
          {a.grupe_neacoperite.length > 0 && <span className="w-full text-xs text-ink-muted">Neacoperite: {a.grupe_neacoperite.join(', ')}</span>}
        </li>
      ))}
    </ul>
  )
}

function Grila({ sedinte, conflicte, aleasa, onAlege }: { sedinte: Sedinta[]; conflicte: Conflict[]; aleasa: string | null; onAlege: (k: string) => void }) {
  const cuConflict = new Set(conflicte.map((c) => cheie(c)))
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] border-separate border-spacing-1 text-sm">
        <thead>
          <tr>
            <th scope="col" className="w-16 text-left text-xs font-normal text-ink-muted">
              <span className="sr-only">Ora</span>
            </th>
            {ZILE.map((z) => (
              <th key={z} scope="col" className="text-center text-xs font-semibold text-ink">
                {NUME_ZI[z]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {SLOTURI.map((slot) => (
            <tr key={slot}>
              <th scope="row" className="pr-2 text-left align-top font-mono text-sm font-normal text-ink-muted">
                {interval(slot)}
              </th>
              {ZILE.map((zi) => (
                <td key={zi} className="h-14 bg-canvas p-1 align-top">
                  <div className="space-y-1">
                    {sedinte
                      .filter((s) => s.zi === zi && s.slot === slot)
                      .map((s) => {
                        const k = cheie(s)
                        const rau = cuConflict.has(k)
                        return (
                          <button
                            key={k}
                            type="button"
                            aria-pressed={aleasa === k}
                            onClick={() => onAlege(k)}
                            className={`block w-full px-1.5 py-1 text-left text-xs leading-tight ${
                              aleasa === k ? 'pixel-frame-flat bg-accent text-void' : rau ? 'bg-coral text-void' : 'bg-surface-2 text-ink hover:text-gold'
                            }`}
                          >
                            <span className="flex items-center gap-1 font-semibold">
                              {s.fixata && <LockIcon className="h-3 w-3 shrink-0" aria-label="fixată" />}
                              {s.materie}
                            </span>
                            <span className="block">{s.tutor}</span>
                            {s.conflicte > 0 && <span className="block opacity-80">{s.conflicte} grupe cu oră</span>}
                            {rau && <span className="sr-only">, are conflict</span>}
                          </button>
                        )
                      })}
                  </div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Planificare({ cid, onSchimbat }: { cid: number; onSchimbat: () => void }) {
  const { data: detaliu, reincarca: reincarcaDetaliu } = useApi<StareCampanieDetaliu>(`${URL_ADMIN}/campanie/${cid}`)
  const { data: ultima, setData: setRulare, eroare, seIncarca } = useApi<Rulare | null>(`${URL_ADMIN}/campanie/${cid}/planificare`)
  const [limita, setLimita] = useState(60)
  const [sedinte, setSedinte] = useState<Sedinta[]>([])
  const [verificare, setVerificare] = useState<RezultatVerificare | null>(null)
  const [aleasa, setAleasa] = useState<string | null>(null)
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
      setSedinte(rulare.rezultat.sedinte)
      setVerificare({ conflicte: [], acoperire: rulare.rezultat.acoperire })
      setAleasa(null)
    }
  }, [rulare?.id, rulare?.rezultat])

  const verifica = async (lista: Sedinta[]) => {
    setSedinte(lista)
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
      const r = await api.post<RezultatPublicare>(`${URL_ADMIN}/campanie/${cid}/publica`, { sedinte: sedinte.map(simpla) })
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
  const s = sedinte.find((x) => cheie(x) === aleasa) ?? null
  const conflicte = verificare?.conflicte ?? []
  const subPrag = (verificare?.acoperire ?? []).filter((a) => a.sub_prag).length
  const muta = (zi: Zi, slot: number) => s && void verifica(sedinte.map((x) => (x === s ? { ...x, zi, slot } : x))).then(() => setAleasa(cheie({ ...s, zi, slot })))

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
          <Sectiune titlu={`Ședințele propuse · ${sedinte.length}`}>
            <div className="space-y-4">
              <p className="text-sm text-ink-muted">Apasă pe o ședință ca s-o muți sau s-o fixezi. Roșu = conflict.</p>
              <Grila sedinte={sedinte} conflicte={conflicte} aleasa={aleasa} onAlege={(k) => setAleasa(aleasa === k ? null : k)} />
              {s && (
                <div className="flex flex-wrap items-end gap-3 bg-canvas p-3">
                  <div className="min-w-0 basis-full text-sm font-semibold text-ink">
                    {s.materie} · {s.tutor}
                  </div>
                  <div className="w-36">
                    <Camp eticheta="Ziua">
                      <select className={INPUT} value={s.zi} onChange={(e) => muta(e.target.value as Zi, s.slot)}>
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
                      <select className={INPUT} value={s.slot} onChange={(e) => muta(s.zi, Number(e.target.value))}>
                        {SLOTURI.map((x) => (
                          <option key={x} value={x}>
                            {interval(x)}
                          </option>
                        ))}
                      </select>
                    </Camp>
                  </div>
                  <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
                    <input type="checkbox" className={bifa} checked={s.fixata} onChange={() => setSedinte(sedinte.map((x) => (x === s ? { ...x, fixata: !x.fixata } : x)))} />
                    Fixată (rămâne la re-rulare)
                  </label>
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
          <Sectiune titlu="Acoperirea pe materie">
            <div className="space-y-4">
              <Acoperire lista={verificare?.acoperire ?? []} />
              {subPrag > 0 && (
                <p className="text-sm text-ink-muted">Publicarea e blocată cât timp o materie e sub prag. Coboară pragul poziției (cu motiv) sau ajustează ședințele.</p>
              )}
              <div className="flex flex-wrap gap-3">
                <Buton varianta="primar" disabled={!poatePublica || ruleaza || conflicte.length > 0 || subPrag > 0} onClick={() => void publica()}>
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
