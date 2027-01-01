import { useMemo, useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Mesaj, SeIncarca, Sectiune } from '../ui'
import { URL_ADMIN, type MateriiOrar, type Pozitie, type Pozitii as PozitiiRaspuns, type PozitiiDeschise } from '../../tutoriate/api'

/* Pozițiile campaniei, direct în lista materiilor din orarul semestrului (#42): pe fiecare materie,
   un incrementator cu numărul de tutoriate (0 = poziție închisă). O poziție deschisă arată, compact,
   seriile țintă (toate grupele lor trebuie să poată ajunge la un tutoriat) și candidații. Limita
   specializării (1 la MATE / CTI, 2 la INFO) se poate depăși doar cu motiv (#43). „Deschide o poziție
   la toate” (#53) deschide, dintr-o apăsare, câte un tutoriat la fiecare materie încă închisă. */

type MaterieRand = MateriiOrar['materii'][number]

const fara = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const bifa = 'h-4 w-4 accent-[var(--color-accent)]'
/** Cât acceptă API-ul pe o poziție. */
const MAX_ABSOLUT = 10

function Incrementator({ n, max, eticheta, onSchimba }: { n: number; max: number; eticheta: string; onSchimba: (n: number) => void }) {
  return (
    <div className="flex shrink-0 items-center gap-1" role="group" aria-label={`Tutoriate la ${eticheta}`}>
      <Buton className="w-11 px-0" disabled={n === 0} onClick={() => onSchimba(n - 1)} aria-label={`Mai puține tutoriate la ${eticheta}`}>
        −
      </Buton>
      <span className="w-8 text-center text-sm font-semibold text-ink" aria-live="polite">
        {n}
      </span>
      <Buton className="w-11 px-0" disabled={n >= max} onClick={() => onSchimba(n + 1)} aria-label={`Mai multe tutoriate la ${eticheta}`}>
        +
      </Buton>
    </div>
  )
}

function RandMaterie({ m, p, onSchimbat, cid }: { m: MaterieRand; p: Pozitie | undefined; onSchimbat: () => void; cid: number }) {
  const [eroare, setEroare] = useState<string | null>(null)
  // creșterea peste limită așteaptă motivul
  const [cerut, setCerut] = useState<number | null>(null)
  const [motiv, setMotiv] = useState('')
  const ruleaza = async (fn: () => Promise<unknown>) => {
    try {
      await fn()
      setEroare(null)
      setCerut(null)
      onSchimbat()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }
  const n = p?.nr_tutoriate ?? 0
  const schimba = (nou: number) => {
    if (!p) {
      return void ruleaza(() =>
        api.post(`${URL_ADMIN}/campanie/${cid}/pozitii`, { id_materie: m.id_materie, specializare: m.specializare, an_studiu: m.an_studiu, nr_tutoriate: nou }),
      )
    }
    if (nou === 0) {
      if (!confirm(`Închizi poziția ${m.materie} (${m.specializare}, anul ${m.an_studiu})?`)) return
      return void ruleaza(() => api.del(`${URL_ADMIN}/pozitii/${p.id}`))
    }
    if (nou > p.max_tutoriate && !p.motiv_peste_limita) return setCerut(nou)
    void ruleaza(() => api.put(`${URL_ADMIN}/pozitii/${p.id}`, { nr_tutoriate: nou }))
  }
  const confirmaPesteLimita = () =>
    p && cerut !== null && void ruleaza(() => api.put(`${URL_ADMIN}/pozitii/${p.id}`, { nr_tutoriate: cerut, motiv_peste_limita: motiv }))
  const comutaSeria = (serie: string) => {
    if (!p) return
    const nou = p.serii.includes(serie) ? p.serii.filter((x) => x !== serie) : [...p.serii, serie]
    void ruleaza(() => api.put(`${URL_ADMIN}/pozitii/${p.id}`, { serii: nou }))
  }

  return (
    <li className={`space-y-2 px-3 py-1.5 ${p ? 'bg-surface-2' : 'bg-canvas'}`}>
      <div className="flex min-h-11 items-center gap-3">
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm text-ink">{m.materie}</span>
          <span className="block text-xs text-ink-muted">
            {p ? (
              <span className={p.nr_tutori === 0 ? 'text-coral' : ''}>
                {p.nr_tutori} {p.nr_tutori === 1 ? 'candidat' : 'candidați'}
              </span>
            ) : (
              `seriile ${m.serii.join(', ')}`
            )}
          </span>
        </span>
        <Incrementator n={cerut ?? n} max={MAX_ABSOLUT} eticheta={m.materie} onSchimba={schimba} />
      </div>
      {p && cerut !== null && (
        <div className="space-y-2 pb-1">
          <Camp
            eticheta={`Motivul pentru ${cerut} tutoriate`}
            ajutor={`La ${m.specializare} limita e ${p.max_tutoriate}; peste ea, doar cu motiv (de exemplu practica la CTI anul 2).`}
          >
            <input className={INPUT} maxLength={300} value={motiv} onChange={(e) => setMotiv(e.target.value)} />
          </Camp>
          <div className="flex gap-2">
            <Buton varianta="primar" disabled={!motiv.trim()} onClick={confirmaPesteLimita}>
              Salvează
            </Buton>
            <Buton onClick={() => setCerut(null)}>Renunță</Buton>
          </div>
        </div>
      )}
      {p?.motiv_peste_limita && (
        <p className="text-xs text-gold">
          Peste limita de {p.max_tutoriate}: {p.motiv_peste_limita}
        </p>
      )}
      {p && (
        <fieldset className="flex flex-wrap items-center gap-x-4 gap-y-1 pb-1 text-sm text-ink">
          <legend className="sr-only">Seriile țintă la {m.materie}</legend>
          <span className="text-xs text-ink-muted">Seriile țintă:</span>
          {m.serii.map((serie) => (
            <label key={serie} className="flex min-h-8 items-center gap-2">
              <input type="checkbox" className={bifa} checked={p.serii.includes(serie)} onChange={() => comutaSeria(serie)} />
              {serie}
            </label>
          ))}
        </fieldset>
      )}
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
    </li>
  )
}

export function Pozitii({ cid, onSchimbat }: { cid: number; onSchimbat: () => void }) {
  const pozitii = useApi<PozitiiRaspuns>(`${URL_ADMIN}/campanie/${cid}/pozitii`)
  const materii = useApi<MateriiOrar>(`${URL_ADMIN}/campanie/${cid}/materii`)
  const [filtru, setFiltru] = useState('')
  const [doarDeschise, setDoarDeschise] = useState(false)
  const [laToate, setLaToate] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)

  const reincarca = () => {
    pozitii.reincarca()
    materii.reincarca()
    onSchimbat()
  }

  const dupaId = useMemo(() => new Map((pozitii.data?.pozitii ?? []).map((p) => [p.id, p])), [pozitii.data])

  const grupuri = useMemo(() => {
    const q = fara(filtru.trim())
    const g = new Map<string, MaterieRand[]>()
    for (const x of materii.data?.materii ?? []) {
      if (q && !fara(`${x.materie} ${x.specializare}`).includes(q)) continue
      if (doarDeschise && x.id_pozitie === null) continue
      const cheie = `${x.specializare} · anul ${x.an_studiu}`
      g.set(cheie, [...(g.get(cheie) ?? []), x])
    }
    return [...g.entries()]
  }, [materii.data, filtru, doarDeschise])

  const deschise = pozitii.data?.pozitii ?? []
  const faraCandidati = deschise.filter((p) => p.nr_tutori === 0).length
  const inchise = (materii.data?.materii ?? []).filter((m) => m.id_pozitie === null).length

  const deschideLaToate = async () => {
    if (!confirm(`Deschizi câte o poziție (un tutoriat, toate seriile) la cele ${inchise} materii fără poziție? Pozițiile deja deschise rămân neschimbate.`)) return
    try {
      const r = await api.post<PozitiiDeschise>(`${URL_ADMIN}/campanie/${cid}/pozitii/toate`, {})
      setLaToate({ ton: 'ok', text: r.deschise === 1 ? 'Am deschis o poziție.' : `Am deschis ${r.deschise} poziții.` })
      reincarca()
    } catch (e) {
      setLaToate({ ton: 'eroare', text: (e as Error).message })
    }
  }

  return (
    <Sectiune titlu={`Pozițiile campaniei${pozitii.data ? ` · ${deschise.length} deschise` : ''}`}>
      <div className="space-y-4">
        <p className="text-sm text-ink-muted">
          Alege câte tutoriate are fiecare materie cu − / +; la 0 poziția e închisă. La o poziție deschisă bifezi seriile țintă.
          {faraCandidati > 0 && <span className="text-coral"> {faraCandidati} poziții n-au încă niciun tutor acceptat.</span>}
        </p>
        <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
          <div className="w-full max-w-sm">
            <Camp eticheta="Caută o materie">
              <input className={INPUT} placeholder="caută…" value={filtru} onChange={(e) => setFiltru(e.target.value)} />
            </Camp>
          </div>
          <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
            <input type="checkbox" className={bifa} checked={doarDeschise} onChange={(e) => setDoarDeschise(e.target.checked)} />
            Doar pozițiile deschise
          </label>
          <Buton className="sm:ml-auto" disabled={!materii.data || inchise === 0} onClick={() => void deschideLaToate()}>
            Deschide o poziție la toate{materii.data && inchise > 0 ? ` (${inchise})` : ''}
          </Buton>
        </div>
        {laToate && <Mesaj ton={laToate.ton}>{laToate.text}</Mesaj>}
        {pozitii.eroare && <Mesaj ton="eroare">{pozitii.eroare}</Mesaj>}
        {materii.eroare && <Mesaj ton="eroare">{materii.eroare}</Mesaj>}
        {!materii.data || !pozitii.data ? (
          <SeIncarca />
        ) : materii.data.materii.length === 0 ? (
          <p className="text-sm text-ink-muted">Semestrul campaniei nu are încă un orar încărcat.</p>
        ) : grupuri.length === 0 ? (
          <p className="text-sm text-ink-muted">Nimic nu se potrivește.</p>
        ) : (
          grupuri.map(([titlu, lista]) => (
            <div key={titlu}>
              <h3 className="hud mb-2 text-gold">{titlu}</h3>
              <ul className="grid gap-1 md:grid-cols-2">
                {lista.map((m) => (
                  <RandMaterie
                    key={`${m.id_materie}-${m.specializare}-${m.an_studiu}`}
                    m={m}
                    p={m.id_pozitie !== null ? dupaId.get(m.id_pozitie) : undefined}
                    cid={cid}
                    onSchimbat={reincarca}
                  />
                ))}
              </ul>
            </div>
          ))
        )}
      </div>
    </Sectiune>
  )
}
