import { useEffect, useRef, useState, type ReactNode } from 'react'
import { AlegeDepartament } from '../../components/Departament'
import { ImportaVoluntari } from './ImportaVoluntari'
import { ChevronIcon } from '../../components/icons'
import { AdminPage, INPUT, Insigna, Mesaj, SeIncarca } from '../../components/ui'
import { cuNumar } from '../../calendar/api'
import { useDepartamente, type Departament } from '../../lib/departamente'
import { api, useApi } from '../../lib/http'

type Voluntar = {
  id: number
  nume: string
  email: string | null
  rol: string
  e_admin: boolean
  din_sso: string[]
  acordate: string[]
  departament: number | null
  traininguri: number[]
}

type Raspuns = {
  voluntari: Voluntar[]
  total: number
  pagina: number
  pagini: number
  /* id-ul departamentului (sau „fara”) → câți voluntari, după căutare și training */
  pe_departament: Record<string, number>
  toti: number
  chei: { cheie: string; eticheta: string }[]
  eu: number | null
  poate_da: string[]
}

/* „Voluntari”: departamentul fiecăruia, trainingurile făcute la alte departamente (care îi
   arată și evenimentele acelora) și rolurile din Orar, cu regulile din „Utilizatori”. Lângă
   căutare, importul departamentelor dintr-un CSV. */
export function VoluntariView() {
  const departamente = useDepartamente()
  const [q, setQ] = useState('')
  const [cautare, setCautare] = useState('')
  const [departament, setDepartament] = useState('')
  const [training, setTraining] = useState('')
  const [pagina, setPagina] = useState(1)
  const inceput = useRef<HTMLDivElement>(null)
  const mergiLa = (n: number) => {
    setPagina(n)
    inceput.current?.scrollIntoView({ block: 'start' })
  }
  useEffect(() => {
    const t = setTimeout(() => setCautare(q.trim()), 250)
    return () => clearTimeout(t)
  }, [q])
  // un filtru nou începe de la prima pagină
  useEffect(() => setPagina(1), [cautare, departament, training])

  const p = new URLSearchParams()
  if (cautare) p.set('q', cautare)
  if (departament) p.set('departament', departament)
  if (training) p.set('training', training)
  if (pagina > 1) p.set('pagina', String(pagina))
  const qs = p.toString()
  const { data, setData, eroare, seIncarca, reincarca } = useApi<Raspuns>(`/api/admin/voluntari${qs ? `?${qs}` : ''}`)
  const [eroareSalvare, setEroareSalvare] = useState<string | null>(null)

  const trimite = (cerere: Promise<Voluntar>, numaratoriNoi = false) =>
    cerere
      .then((v) => {
        setEroareSalvare(null)
        setData((d) => (d ? { ...d, voluntari: d.voluntari.map((x) => (x.id === v.id ? v : x)) } : d))
        // departamentul schimbat mută voluntarul între filtre: se recitesc numărătorile
        if (numaratoriNoi) reincarca()
      })
      .catch((e: Error) => setEroareSalvare(e.message))

  const deps = departamente ?? []
  const filtru = (valoare: string, eticheta: ReactNode, n: number | undefined, culoare?: string) => {
    const activ = departament === valoare
    return (
      <button
        key={valoare || 'toti'}
        type="button"
        aria-pressed={activ}
        onClick={() => setDepartament(valoare)}
        className={`inline-flex min-h-11 items-center gap-2 px-3 text-sm ${
          activ ? 'pixel-frame-flat bg-accent font-semibold text-void [--px-c:var(--color-accent-strong)]' : 'bg-surface-2 text-ink-muted hover:text-ink'
        }`}
      >
        {culoare && <span aria-hidden="true" className="h-2.5 w-2.5 shrink-0 outline-1 outline-void/40" style={{ background: culoare }} />}
        {eticheta}
        <span className={`font-mono text-xs ${activ ? 'text-void/80' : 'text-ink-muted'}`}>{n ?? 0}</span>
      </button>
    )
  }

  return (
    <AdminPage
      lat
      titlu="Voluntari"
      descriere="Departamentul fiecărui voluntar, trainingurile făcute la alte departamente (cu ele vede și evenimentele acelora) și rolurile din Orar. Voluntarii își pot alege singuri departamentul din „Orarul meu”."
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {eroareSalvare && <Mesaj ton="eroare">{eroareSalvare}</Mesaj>}

      <div className="space-y-3">
        <div className="relative flex flex-wrap items-stretch gap-2">
          <label htmlFor="cauta-voluntari" className="sr-only">
            Caută un voluntar
          </label>
          <input
            id="cauta-voluntari"
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="caută după nume sau email"
            className={`${INPUT} min-w-0 flex-[1_1_14rem]`}
          />
          <label htmlFor="filtru-training" className="sr-only">
            Trainingul
          </label>
          <select id="filtru-training" value={training} onChange={(e) => setTraining(e.target.value)} className={`${INPUT} flex-[1_1_12rem] sm:max-w-64`}>
            <option value="">orice training</option>
            {deps.map((d) => (
              <option key={d.id} value={d.id}>
                training la {d.nume}
              </option>
            ))}
          </select>
          <ImportaVoluntari departamente={deps} onImportat={reincarca} />
        </div>
        {/* telefon: un select (patru rânduri de butoane ar împinge lista mult în jos) */}
        <label htmlFor="filtru-departament" className="sr-only">
          Departamentul
        </label>
        <select id="filtru-departament" value={departament} onChange={(e) => setDepartament(e.target.value)} className={`${INPUT} sm:hidden`}>
          <option value="">toate departamentele · {data?.toti ?? 0}</option>
          {deps.map((d) => (
            <option key={d.id} value={d.id}>
              {d.nume} · {data?.pe_departament[String(d.id)] ?? 0}
            </option>
          ))}
          <option value="fara">fără departament · {data?.pe_departament.fara ?? 0}</option>
        </select>
        <div className="hidden flex-wrap gap-2 sm:flex" role="group" aria-label="Departamentul">
          {filtru('', 'Toți', data?.toti)}
          {deps.map((d) => filtru(String(d.id), d.nume, data?.pe_departament[String(d.id)], d.culoare))}
          {filtru('fara', 'Fără departament', data?.pe_departament.fara)}
        </div>
      </div>

      {!data ? (
        !eroare && <SeIncarca />
      ) : (
        <div ref={inceput} className="@container scroll-mt-4 space-y-3">
          <p className="text-sm text-ink-muted" aria-live="polite">
            {cuNumar(data.total, 'voluntar', 'voluntari')}
            {seIncarca && ' · se caută…'}
          </p>
          {data.voluntari.length === 0 ? (
            <p className="text-sm text-ink-muted">
              {cautare || departament || training ? 'Niciun voluntar nu se potrivește.' : 'Niciun voluntar încă: apar după prima conectare cu un cont @asmi.ro.'}
            </p>
          ) : (
            <>
              <div aria-hidden="true" className="hud hidden gap-4 px-4 text-[0.65rem] text-ink-muted @4xl:grid @4xl:grid-cols-[minmax(0,1fr)_14rem_minmax(0,1.3fr)_8rem]">
                <span>Voluntar</span>
                <span>Departament</span>
                <span>Traininguri</span>
                <span>Roluri</span>
              </div>
              <ul className="space-y-3">
                {data.voluntari.map((v) => (
                  <li key={v.id}>
                    <RandVoluntar v={v} r={data} departamente={deps} onSalveaza={trimite} />
                  </li>
                ))}
              </ul>
            </>
          )}
          {data.pagini > 1 && (
            <nav aria-label="Pagini" className="flex items-center justify-center gap-2 pt-2">
              <button
                type="button"
                disabled={data.pagina <= 1}
                onClick={() => mergiLa(data.pagina - 1)}
                className="pixel-frame pixel-press flex h-11 w-11 items-center justify-center bg-surface-2 text-ink disabled:opacity-40"
                aria-label="Pagina anterioară"
              >
                <ChevronIcon className="h-3 w-3 rotate-180" />
              </button>
              <span className="min-w-28 text-center text-sm text-ink">
                pagina {data.pagina} din {data.pagini}
              </span>
              <button
                type="button"
                disabled={data.pagina >= data.pagini}
                onClick={() => mergiLa(data.pagina + 1)}
                className="pixel-frame pixel-press flex h-11 w-11 items-center justify-center bg-surface-2 text-ink disabled:opacity-40"
                aria-label="Pagina următoare"
              >
                <ChevronIcon className="h-3 w-3" />
              </button>
            </nav>
          )}
        </div>
      )}
    </AdminPage>
  )
}

function RandVoluntar({ v, r, departamente, onSalveaza }: {
  v: Voluntar
  r: Raspuns
  departamente: Departament[]
  onSalveaza: (p: Promise<Voluntar>, numaratoriNoi?: boolean) => Promise<void>
}) {
  const [roluri, setRoluri] = useState(false)
  const [lucreaza, setLucreaza] = useState(false)
  const url = `/api/admin/voluntari/${v.id}`
  const trimite = (p: Promise<Voluntar>, numaratoriNoi = false) => {
    setLucreaza(true)
    onSalveaza(p, numaratoriNoi).finally(() => setLucreaza(false))
  }

  const eu = r.eu === v.id
  const suntAdmin = r.poate_da.includes('utilizatori')
  const protejat = !suntAdmin && (v.e_admin || v.din_sso.includes('utilizatori') || v.acordate.includes('utilizatori'))
  const roluriActive = r.chei.filter(({ cheie }) => v.e_admin || v.din_sso.includes(cheie) || v.acordate.includes(cheie))
  // trainingurile: la departamentele active (și la cele oprite, dacă le are), fără al lui
  const deTraining = departamente.filter((d) => d.id !== v.departament && (d.activ || v.traininguri.includes(d.id)))
  const comutaTraining = (id: number) => {
    const ids = v.traininguri.includes(id) ? v.traininguri.filter((x) => x !== id) : [...v.traininguri, id]
    trimite(api.put<Voluntar>(`${url}/traininguri`, { ids }))
  }
  const comutaRol = (cheie: string, pornit: boolean) => {
    const chei = pornit ? [...v.acordate, cheie] : v.acordate.filter((c) => c !== cheie)
    trimite(api.put<Voluntar>(`${url}/permisiuni`, { chei }))
  }

  return (
    <article className="pixel-frame bg-surface p-3 @md:p-4" aria-busy={lucreaza}>
      <div className="grid gap-3 @4xl:grid-cols-[minmax(0,1fr)_14rem_minmax(0,1.3fr)_8rem] @4xl:items-center @4xl:gap-4">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-ink">
            {v.nume} {eu && <span className="font-normal text-ink-muted">(tu)</span>}
          </h2>
          {v.email && <p className="break-all text-xs text-ink-muted">{v.email}</p>}
          {v.e_admin && (
            <span className="mt-1 inline-block">
              <Insigna ton="avertisment">CDDD · admin</Insigna>
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <span className="text-xs text-ink-muted @4xl:hidden">Departament</span>
          <AlegeDepartament
            departamente={departamente}
            ales={v.departament}
            lucreaza={lucreaza}
            eticheta={`Departamentul lui ${v.nume}`}
            onAlege={(id) => trimite(api.put<Voluntar>(`${url}/departament`, { id_departament: id }), true)}
          />
        </div>

        <div className="min-w-0">
          <span className="mb-1 block text-xs text-ink-muted @4xl:hidden">Traininguri</span>
          {deTraining.length === 0 ? (
            <span className="text-xs text-ink-muted">—</span>
          ) : (
            <div className="flex flex-wrap gap-1" role="group" aria-label={`Trainingurile lui ${v.nume}`}>
              {deTraining.map((d) => {
                const facut = v.traininguri.includes(d.id)
                return (
                  <button
                    key={d.id}
                    type="button"
                    aria-pressed={facut}
                    disabled={lucreaza}
                    onClick={() => comutaTraining(d.id)}
                    title={facut ? `A făcut trainingul la ${d.nume}` : `Bifează trainingul la ${d.nume}`}
                    className={`inline-flex min-h-8 max-w-full items-center gap-1.5 px-2 text-xs disabled:opacity-60 ${
                      facut ? 'pixel-frame-flat bg-surface-2 text-ink [--px-c:var(--color-accent)]' : 'bg-canvas text-ink-muted hover:text-ink'
                    }`}
                  >
                    <span aria-hidden="true" className={`h-2.5 w-2.5 shrink-0 ${facut ? '' : 'opacity-40'}`} style={{ background: d.culoare }} />
                    <span className="truncate">{d.nume}</span>
                    {facut && <span aria-hidden="true" className="text-accent">✓</span>}
                  </button>
                )
              })}
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={() => setRoluri((x) => !x)}
          aria-expanded={roluri}
          aria-controls={`roluri-${v.id}`}
          className="flex min-h-11 items-center justify-between gap-2 bg-surface-2 px-3 text-left text-sm text-ink hover:text-accent"
        >
          <span>
            Roluri <span className="font-mono text-xs text-ink-muted">{roluriActive.length}</span>
          </span>
          <ChevronIcon className={`h-3 w-3 shrink-0 ${roluri ? '-rotate-90' : 'rotate-90'}`} />
        </button>
      </div>

      {!roluri && roluriActive.length > 0 && !v.e_admin && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {roluriActive.map(({ cheie, eticheta }) => (
            <span key={cheie} className="bg-canvas px-2 py-0.5 text-xs text-ink-muted" title={eticheta}>
              {eticheta.split(':')[0]}
            </span>
          ))}
        </div>
      )}

      {roluri && (
        <fieldset id={`roluri-${v.id}`} className="mt-3 min-w-0 border-t-2 border-line pt-3">
          <legend className="sr-only">Rolurile lui {v.nume}</legend>
          {eu && <p className="mb-2 text-xs text-ink-muted">Contul propriu îl modifică alt cont.</p>}
          {protejat && !eu && <p className="mb-2 text-xs text-ink-muted">Contul acesta îl modifică doar un admin.</p>}
          <ul className="grid gap-1 @xl:grid-cols-2 @4xl:grid-cols-3">
            {r.chei.map(({ cheie, eticheta }) => {
              const dinSso = v.e_admin || v.din_sso.includes(cheie)
              const blocata = dinSso || eu || protejat || lucreaza || !r.poate_da.includes(cheie)
              return (
                <li key={cheie}>
                  <label className={`flex min-h-11 items-start gap-3 px-2 py-2 text-sm ${blocata ? 'text-ink-muted' : 'cursor-pointer text-ink hover:bg-surface-2'}`}>
                    <input
                      type="checkbox"
                      className="mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-accent)]"
                      checked={dinSso || v.acordate.includes(cheie)}
                      disabled={blocata}
                      onChange={(e) => comutaRol(cheie, e.target.checked)}
                    />
                    <span className="min-w-0">
                      {eticheta}
                      {dinSso && <span className="ml-1 text-xs text-accent">· din SSO</span>}
                    </span>
                  </label>
                </li>
              )
            })}
          </ul>
        </fieldset>
      )}
    </article>
  )
}
