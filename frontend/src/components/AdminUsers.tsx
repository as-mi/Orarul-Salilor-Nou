import { ChevronIcon } from './icons'
import { useEffect, useState } from 'react'
import type { ProfesorRef } from '../lib/api'
import { api, useApi } from '../lib/http'
import { AlegeProfesor } from './AlegeProfesor'
import { AdminPage, Buton, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from './ui'

type Cont = {
  id: number
  nume: string
  email: string | null
  rol: string
  profesor: ProfesorRef | null
  cerere: ProfesorRef | null
  e_admin: boolean
  din_sso: string[]
  acordate: string[]
}

type Raspuns = {
  utilizatori: Cont[]
  /* cererile în așteptare, toate, indiferent de căutare */
  cereri: Cont[]
  chei: { cheie: string; eticheta: string }[]
  roluri: string[]
  eu: number | null
  /* ce poate bifa contul curent: adminii tot, ceilalți doar ce au (fără „utilizatori”) */
  poate_da: string[]
}

const ETICHETE_ROL: Record<string, string> = { student: 'Student', voluntar: 'Voluntar', profesor: 'Profesor' }

/* „Utilizatori”: rolul local al fiecărui cont, permisiunile acordate peste cele din SSO și
   cererile rolului de profesor. Ce vine din SSO se schimbă din Keycloak, nu de aici. */
export function AdminUsers() {
  const [q, setQ] = useState('')
  const [cautare, setCautare] = useState('')
  useEffect(() => {
    const t = setTimeout(() => setCautare(q.trim()), 250)
    return () => clearTimeout(t)
  }, [q])

  const { data, setData, eroare, seIncarca } = useApi<Raspuns>(
    `/api/admin/utilizatori${cautare ? `?q=${encodeURIComponent(cautare)}` : ''}`,
  )
  const [eroareSalvare, setEroareSalvare] = useState<string | null>(null)

  const inlocuieste = (c: Cont) => {
    setEroareSalvare(null)
    setData((d) =>
      d
        ? {
            ...d,
            utilizatori: d.utilizatori.map((u) => (u.id === c.id ? c : u)),
            cereri: c.cerere ? d.cereri.map((u) => (u.id === c.id ? c : u)) : d.cereri.filter((u) => u.id !== c.id),
          }
        : d,
    )
  }
  const trimite = (p: Promise<Cont>) => p.then(inlocuieste).catch((e: Error) => setEroareSalvare(e.message))

  const cereri = data?.cereri ?? []

  return (
    <AdminPage
      titlu="Utilizatori"
      descriere="Rolul fiecărui cont și permisiunile acordate în Orar, peste cele din SSO-ul ASMI. Rolul de admin și permisiunile din SSO se schimbă din Keycloak."
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {eroareSalvare && <Mesaj ton="eroare">{eroareSalvare}</Mesaj>}

      {cereri.length > 0 && (
        <Sectiune titlu={`Cereri de profesor · ${cereri.length}`}>
          <ul className="space-y-3">
            {cereri.map((u) => (
              <li key={u.id} className="flex flex-col gap-3 bg-surface-2 p-3 sm:flex-row sm:items-center sm:justify-between">
                <p className="min-w-0 text-sm text-ink">
                  <strong>{u.nume}</strong>
                  {u.email && <span className="break-all text-ink-muted"> · {u.email}</span>}
                  <br />
                  cere să fie <span className="text-gold">{u.cerere!.nume}</span>
                </p>
                <div className="flex shrink-0 gap-2">
                  <Buton
                    varianta="primar"
                    onClick={() => trimite(api.post<Cont>(`/api/admin/utilizatori/${u.id}/cerere`, { actiune: 'aproba' }))}
                  >
                    Aprobă
                  </Buton>
                  <Buton
                    varianta="pericol"
                    onClick={() => trimite(api.post<Cont>(`/api/admin/utilizatori/${u.id}/cerere`, { actiune: 'respinge' }))}
                  >
                    Respinge
                  </Buton>
                </div>
              </li>
            ))}
          </ul>
        </Sectiune>
      )}

      <div className="max-w-sm">
        <label htmlFor="cauta-utilizatori" className="sr-only">
          Caută un cont
        </label>
        <input
          id="cauta-utilizatori"
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="caută după nume sau email"
          className={INPUT}
        />
        {data && seIncarca && <p className="mt-1 text-xs text-ink-muted">se caută…</p>}
      </div>

      {!data ? (
        !eroare && <SeIncarca />
      ) : data.utilizatori.length === 0 ? (
        <p className="text-sm text-ink-muted">
          {cautare ? 'Niciun cont nu se potrivește.' : 'Niciun cont încă: conturile apar la prima intrare cu SSO.'}
        </p>
      ) : (
        <ul className="space-y-5">
          {data.utilizatori.map((u) => (
            <li key={u.id}>
              <CardCont u={u} r={data} onSalveaza={trimite} />
            </li>
          ))}
        </ul>
      )}
    </AdminPage>
  )
}

function CardCont({ u, r, onSalveaza }: { u: Cont; r: Raspuns; onSalveaza: (p: Promise<Cont>) => Promise<void> }) {
  const [alegeProfesor, setAlegeProfesor] = useState(false)
  // telefon: permisiunile (o listă lungă pe fiecare cont) stau strânse până le deschizi
  const [permisiuni, setPermisiuni] = useState(false)
  const active = r.chei.filter(({ cheie }) => u.e_admin || u.din_sso.includes(cheie) || u.acordate.includes(cheie)).length
  // cât timp pleacă o modificare, cardul e blocat: următoarea pornește de la răspunsul ei
  const [salveaza, setSalveaza] = useState(false)
  const eu = r.eu === u.id
  const suntAdmin = r.poate_da.includes('utilizatori')
  // conturile adminilor și ale celor care gestionează utilizatori le modifică doar adminii
  const protejat = !suntAdmin && (u.e_admin || u.din_sso.includes('utilizatori') || u.acordate.includes('utilizatori'))
  const blocat = eu || protejat || salveaza
  const url = `/api/admin/utilizatori/${u.id}`

  const trimite = (p: Promise<Cont>) => {
    setSalveaza(true)
    onSalveaza(p).finally(() => setSalveaza(false))
  }
  const schimbaRol = (rol: string) => {
    if (rol === 'profesor') setAlegeProfesor(true)
    else {
      setAlegeProfesor(false)
      trimite(api.put<Cont>(`${url}/rol`, { rol }))
    }
  }
  const comuta = (cheie: string, pornit: boolean) => {
    const chei = pornit ? [...u.acordate, cheie] : u.acordate.filter((c) => c !== cheie)
    trimite(api.put<Cont>(`${url}/permisiuni`, { chei }))
  }

  return (
    <article className="pixel-frame bg-surface p-4 md:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-ink">
            {u.nume} {eu && <span className="text-sm font-normal text-ink-muted">(tu)</span>}
          </h2>
          {u.email && <p className="break-all text-sm text-ink-muted">{u.email}</p>}
          {u.profesor && (
            <p className="mt-1 text-sm text-ink-muted">
              profesor: <span className="text-ink">{u.profesor.nume}</span>
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          {u.e_admin && <Insigna ton="avertisment">admin · SSO</Insigna>}
          {u.cerere && <Insigna ton="avertisment">cerere de profesor</Insigna>}
        </div>
      </div>

      <div className="mt-4 grid gap-5 md:grid-cols-[minmax(0,14rem)_1fr]">
        <div className="space-y-3">
          <label htmlFor={`rol-${u.id}`} className="mb-1.5 block text-xs font-semibold text-ink">
            Rol în Orar
          </label>
          <select
            id={`rol-${u.id}`}
            value={alegeProfesor ? 'profesor' : u.rol}
            disabled={blocat}
            onChange={(e) => schimbaRol(e.target.value)}
            className={INPUT}
          >
            {r.roluri.map((rol) => (
              <option key={rol} value={rol}>
                {ETICHETE_ROL[rol] ?? rol}
              </option>
            ))}
          </select>
          {alegeProfesor && (
            <div className="space-y-2">
              <AlegeProfesor
                eticheta={`Al cui orar e al lui ${u.nume}?`}
                onAlege={(p) => {
                  setAlegeProfesor(false)
                  trimite(api.put<Cont>(`${url}/rol`, { rol: 'profesor', id_profesor: p.id }))
                }}
              />
              <button
                type="button"
                onClick={() => setAlegeProfesor(false)}
                className="min-h-11 text-sm text-ink-muted underline decoration-dotted underline-offset-4 hover:text-gold"
              >
                ← renunță
              </button>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={() => setPermisiuni((d) => !d)}
          aria-expanded={permisiuni}
          aria-controls={`permisiuni-${u.id}`}
          className="flex min-h-11 items-center justify-between gap-3 bg-surface-2 px-3 text-left text-sm md:hidden"
        >
          <span>
            Permisiuni <span className="text-ink-muted">· {active} din {r.chei.length}</span>
          </span>
          <ChevronIcon className={`h-3 w-3 shrink-0 ${permisiuni ? '-rotate-90' : 'rotate-90'}`} />
        </button>
        <fieldset id={`permisiuni-${u.id}`} className={`min-w-0 ${permisiuni ? '' : 'hidden'} md:block`}>
          <legend className="mb-1.5 hidden text-xs font-semibold text-ink md:block">Permisiuni</legend>
          {eu && <p className="mb-2 text-xs text-ink-muted">Contul propriu îl modifică alt cont.</p>}
          {protejat && !eu && <p className="mb-2 text-xs text-ink-muted">Contul acesta îl modifică doar un admin.</p>}
          <ul className="grid gap-1 sm:grid-cols-2">
            {r.chei.map(({ cheie, eticheta }) => {
              const dinSso = u.e_admin || u.din_sso.includes(cheie)
              const acordata = u.acordate.includes(cheie)
              const blocata = dinSso || blocat || !r.poate_da.includes(cheie)
              return (
                <li key={cheie}>
                  <label
                    className={`flex min-h-11 items-start gap-3 px-2 py-2 text-sm ${blocata ? 'text-ink-muted' : 'cursor-pointer text-ink hover:bg-surface-2'}`}
                  >
                    <input
                      type="checkbox"
                      className="mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-accent)]"
                      checked={dinSso || acordata}
                      disabled={blocata}
                      onChange={(e) => comuta(cheie, e.target.checked)}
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
      </div>
    </article>
  )
}
