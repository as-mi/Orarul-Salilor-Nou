import { useMemo, useState, type FormEvent } from 'react'
import { ApiError, api, useApi } from '../../lib/http'
import { AdminPage, Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { azi, dataLunga } from '../../calendar/api'
import { AlegeSala, CinePoateVedea, type OptiuniPublic, type Public } from '../rezervari'

type SalaAdmin = { id: number; slug: string; nume: string; tip: string; nr_locuri: number | null; blocata: boolean }
type Rezervare = {
  id: number
  id_sala: number
  sala: string
  data: string
  ora_inceput: string
  ora_sfarsit: string
  repeta_pana: string | null
  motiv: string
  id_eveniment: number | null
  eveniment: string | null
  in_calendar: boolean
  in_orar_sala: boolean
  public: boolean
  publicuri: (Public & { eticheta: string })[]
}
type Raspuns = { sali: SalaAdmin[]; rezervari: Rezervare[] }

const fara = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

/* Panoul „Săli și rezervări”: o sală blocată nu mai apare niciodată la „săli libere”;
   o rezervare o scoate doar în intervalul ei (o dată sau săptămânal până la o dată). */
export function SaliAdminView() {
  const { data, setData, eroare, reincarca } = useApi<Raspuns>('/api/admin/sali-admin')
  const optiuni = useApi<OptiuniPublic>('/api/admin/calendar/optiuni')

  return (
    <AdminPage
      titlu="Săli și rezervări"
      descriere="Blochează o sală ca să nu mai apară deloc la căutarea sălilor libere, sau rezerv-o pe un interval (o dată ori în fiecare săptămână). O rezervare poate apărea și în Calendarul ASMI sau pe orarul sălii, pentru toată lumea ori doar pentru anumite grupuri."
    >
      {(eroare || optiuni.eroare) && <Mesaj ton="eroare">{eroare ?? optiuni.eroare}</Mesaj>}
      {!data || !optiuni.data ? (
        <SeIncarca />
      ) : (
        <>
          <Rezervari data={data} o={optiuni.data} onSchimbat={reincarca} />
          <SaliBlocate sali={data.sali} onSala={(s) => setData({ ...data, sali: data.sali.map((x) => (x.id === s.id ? s : x)) })} />
        </>
      )}
    </AdminPage>
  )
}

function SaliBlocate({ sali, onSala }: { sali: SalaAdmin[]; onSala: (s: SalaAdmin) => void }) {
  const [filtru, setFiltru] = useState('')
  const [eroare, setEroare] = useState<string | null>(null)
  const fizice = useMemo(() => sali.filter((s) => s.tip === 'fizica'), [sali])
  const lista = useMemo(
    () =>
      fizice
        .filter((s) => fara(s.nume).includes(fara(filtru.trim())))
        .sort((a, b) => Number(b.blocata) - Number(a.blocata) || a.nume.localeCompare(b.nume, 'ro', { numeric: true })),
    [fizice, filtru],
  )
  const blocate = fizice.filter((s) => s.blocata).length

  const comuta = async (s: SalaAdmin) => {
    try {
      const r = await api.put<{ blocata: boolean }>(`/api/admin/sali-admin/${s.id}/blocata`, { blocata: !s.blocata })
      onSala({ ...s, blocata: r.blocata })
      setEroare(null)
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  return (
    <Sectiune titlu={`Săli blocate · ${blocate} din ${fizice.length}`}>
      <div className="space-y-3">
        <label className="block max-w-sm">
          <span className="sr-only">Caută o sală</span>
          <input className={INPUT} placeholder="caută o sală…" value={filtru} onChange={(e) => setFiltru(e.target.value)} />
        </label>
        {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
        <ul className="grid grid-cols-2 gap-1 lg:grid-cols-3">
          {lista.map((s) => (
            <li key={s.id}>
              <button
                type="button"
                role="switch"
                aria-checked={s.blocata}
                onClick={() => void comuta(s)}
                className={`flex min-h-11 w-full items-center gap-2 px-2 py-2 text-left sm:gap-3 sm:px-3 ${s.blocata ? 'bg-navy' : 'bg-canvas hover:bg-surface-2'}`}
              >
                <span
                  aria-hidden
                  className={`pixel-frame-flat flex h-5 w-9 shrink-0 items-center px-0.5 ${
                    s.blocata ? 'justify-end bg-coral [--px-c:var(--color-coral)]' : 'justify-start bg-surface-2'
                  }`}
                >
                  <span className={`h-3.5 w-3.5 ${s.blocata ? 'bg-void' : 'bg-ink-muted'}`} />
                </span>
                <span className={`min-w-0 flex-1 truncate text-sm sm:text-base ${s.blocata ? 'text-coral sm:text-ink' : 'text-ink'}`}>{s.nume}</span>
                <span className={`hidden text-xs sm:inline ${s.blocata ? 'text-coral' : 'text-ink-muted'}`}>{s.blocata ? 'blocată' : 'disponibilă'}</span>
              </button>
            </li>
          ))}
        </ul>
        {lista.length === 0 && <p className="text-sm text-ink-muted">Nicio sală găsită.</p>}
      </div>
    </Sectiune>
  )
}

type Forma = {
  id: number | null
  id_sala: string
  data: string
  ora_inceput: string
  ora_sfarsit: string
  repeta: boolean
  repeta_pana: string
  motiv: string
  in_calendar: boolean
  in_orar_sala: boolean
  public: boolean
  publicuri: Public[]
}
const goala = (): Forma => ({
  id: null, id_sala: '', data: azi(), ora_inceput: '18:00', ora_sfarsit: '20:00', repeta: false, repeta_pana: '', motiv: '',
  in_calendar: false, in_orar_sala: false, public: true, publicuri: [],
})
const dinRezervare = (r: Rezervare): Forma => ({
  id: r.id, id_sala: String(r.id_sala), data: r.data, ora_inceput: r.ora_inceput, ora_sfarsit: r.ora_sfarsit,
  repeta: !!r.repeta_pana, repeta_pana: r.repeta_pana ?? '', motiv: r.motiv,
  in_calendar: r.in_calendar, in_orar_sala: r.in_orar_sala, public: r.public,
  publicuri: r.publicuri.map(({ tip, valoare }) => ({ tip, valoare })),
})
const ro = (iso: string) => iso.split('-').reverse().join('.')

function cand(r: Rezervare): string {
  const zi = dataLunga(r.data)
  if (!r.repeta_pana) return zi
  return `în fiecare ${zi.split(',')[0]}, ${ro(r.data)} – ${ro(r.repeta_pana)}`
}

function Rezervari({ data, o, onSchimbat }: { data: Raspuns; o: OptiuniPublic; onSchimbat: () => void }) {
  const [f, setF] = useState<Forma>(goala)
  const [eroare, setEroare] = useState<string | null>(null)
  const [conflict, setConflict] = useState<string | null>(null)
  const [lucreaza, setLucreaza] = useState(false)
  const set = <K extends keyof Forma>(k: K, v: Forma[K]) => setF((x) => ({ ...x, [k]: v }))
  const nume = (id: string) => data.sali.find((s) => String(s.id) === id)?.nume ?? null
  const afisata = f.in_calendar || f.in_orar_sala
  const oreBune = f.ora_inceput < f.ora_sfarsit
  const fara_grup = afisata && !f.public && f.publicuri.length === 0

  const trimite = async (forteaza = false) => {
    setLucreaza(true)
    setEroare(null)
    const body = {
      id_sala: Number(f.id_sala), data: f.data, ora_inceput: f.ora_inceput, ora_sfarsit: f.ora_sfarsit,
      repeta_pana: f.repeta && f.repeta_pana ? f.repeta_pana : null, motiv: f.motiv,
      in_calendar: f.in_calendar, in_orar_sala: f.in_orar_sala,
      // o rezervare care nu apare nicăieri n-are cui să fie arătată
      public: afisata ? f.public : true, publicuri: afisata && !f.public ? f.publicuri : [],
      forteaza,
    }
    try {
      if (f.id) await api.put(`/api/admin/sali-admin/rezervari/${f.id}`, body)
      else await api.post('/api/admin/sali-admin/rezervari', body)
      setF(goala())
      setConflict(null)
      onSchimbat()
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) setConflict(e.message)
      else setEroare((e as Error).message)
    } finally {
      setLucreaza(false)
    }
  }

  const sterge = async (r: Rezervare) => {
    if (!window.confirm(`Ștergi rezervarea sălii ${r.sala} (${cand(r)})?`)) return
    try {
      await api.del(`/api/admin/sali-admin/rezervari/${r.id}`)
      if (f.id === r.id) setF(goala())
      onSchimbat()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    void trimite()
  }

  const bifa = 'h-4 w-4 accent-[var(--color-accent)]'
  const subtitlu = 'mb-2 text-xs font-semibold text-ink'

  return (
    <Sectiune titlu={f.id ? 'Modifică rezervarea' : 'Rezervare nouă'}>
      <form onSubmit={onSubmit} className="space-y-5">
        <fieldset>
          <legend className={subtitlu}>Când</legend>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Camp eticheta="Data">
              <input type="date" className={INPUT} value={f.data} onChange={(e) => set('data', e.target.value)} required />
            </Camp>
            <Camp eticheta="De la">
              <input type="time" step={900} className={INPUT} value={f.ora_inceput} onChange={(e) => set('ora_inceput', e.target.value)} required />
            </Camp>
            <Camp eticheta="Până la" ajutor={oreBune ? undefined : 'după ora de început'}>
              <input type="time" step={900} className={INPUT} value={f.ora_sfarsit} onChange={(e) => set('ora_sfarsit', e.target.value)} required />
            </Camp>
          </div>
          <div className="mt-2 flex flex-wrap items-end gap-x-6 gap-y-2">
            <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
              <input type="checkbox" className={bifa} checked={f.repeta} onChange={(e) => set('repeta', e.target.checked)} />
              Se repetă în fiecare {dataLunga(f.data).split(',')[0]}
            </label>
            {f.repeta && (
              <div className="w-full sm:w-56">
                <Camp eticheta="Până la data (inclusiv)">
                  <input type="date" className={INPUT} value={f.repeta_pana} min={f.data} onChange={(e) => set('repeta_pana', e.target.value)} required />
                </Camp>
              </div>
            )}
          </div>
        </fieldset>

        <fieldset>
          <legend className={subtitlu}>Sala</legend>
          <AlegeSala
            id={f.id_sala}
            nume={nume(f.id_sala)}
            cerere={
              f.data && oreBune
                ? { data: f.data, ora_inceput: f.ora_inceput, ora_sfarsit: f.ora_sfarsit, repeta_pana: f.repeta ? f.repeta_pana || null : null, exclus: f.id }
                : null
            }
            onAlege={(id) => set('id_sala', id)}
          />
        </fieldset>

        <Camp eticheta="Pentru ce / pentru cine">
          <input className={INPUT} value={f.motiv} onChange={(e) => set('motiv', e.target.value)} placeholder="ex. Ședință voluntari ASMI, Training anul 1" maxLength={160} />
        </Camp>

        <fieldset className="space-y-3">
          <legend className={subtitlu}>Unde se vede</legend>
          <div className="flex flex-wrap gap-2">
            {(
              [
                ['in_calendar', 'În Calendarul ASMI'],
                ['in_orar_sala', 'Pe orarul sălii'],
              ] as const
            ).map(([k, t]) => (
              <button
                key={k}
                type="button"
                aria-pressed={f[k]}
                onClick={() => set(k, !f[k])}
                className={`inline-flex min-h-11 items-center px-3 text-sm ${
                  f[k] ? 'pixel-frame-flat bg-accent text-void [--px-c:var(--color-accent-strong)]' : 'bg-surface-2 text-ink-muted hover:text-ink'
                }`}
              >
                {t}
              </button>
            ))}
          </div>
          {!afisata ? (
            <p className="text-xs text-ink-muted">
              Neafișată: sala doar nu mai apare liberă în interval, iar rezervarea o vezi numai aici.
            </p>
          ) : (
            <>
              <div className={subtitlu}>Cine o vede</div>
              <CinePoateVedea
                nume="vizibil-rezervare"
                ce="rezervarea"
                public={f.public}
                publicuri={f.publicuri}
                onPublic={(v) => set('public', v)}
                onPublicuri={(p) => set('publicuri', p)}
                o={o}
              />
            </>
          )}
        </fieldset>

        {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
        {conflict && (
          <Mesaj ton="avertisment">
            {conflict}
            <div className="mt-2">
              <Buton varianta="pericol" onClick={() => void trimite(true)} disabled={lucreaza}>
                Rezervă oricum
              </Buton>
            </div>
          </Mesaj>
        )}

        <div className="flex flex-col-reverse gap-3 border-t-[3px] border-line pt-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            {f.id && (
              <button
                type="button"
                onClick={() => {
                  setF(goala())
                  setConflict(null)
                }}
                className="text-sm text-ink-muted underline decoration-dotted underline-offset-4 hover:text-accent"
              >
                ← renunță la modificare
              </button>
            )}
          </div>
          <Buton type="submit" varianta="primar" disabled={lucreaza || !f.id_sala || !oreBune || fara_grup} className="sm:min-w-48">
            {f.id ? 'Salvează rezervarea' : 'Rezervă sala'}
          </Buton>
        </div>
      </form>

      <div className="mt-6">
        <h3 className="hud mb-2 text-xs text-ink-muted">Rezervări viitoare · {data.rezervari.length}</h3>
        {data.rezervari.length === 0 ? (
          <p className="text-sm text-ink-muted">Nicio rezervare.</p>
        ) : (
          <ul className="space-y-1">
            {data.rezervari.map((r) => (
              <li key={r.id} className={`flex flex-wrap items-center gap-x-4 gap-y-1 px-3 py-2 ${f.id === r.id ? 'bg-navy' : 'bg-canvas'}`}>
                <span className="w-24 text-base text-ink">{r.sala}</span>
                <span className="min-w-0 flex-1 text-sm text-ink">
                  {cand(r)}, <span className="font-mono">{r.ora_inceput}–{r.ora_sfarsit}</span>
                  {r.motiv && <span className="text-ink-muted"> · {r.motiv}</span>}
                  <span className="mt-1 flex flex-wrap gap-1.5">
                    {r.in_calendar && <Insigna>în calendar</Insigna>}
                    {r.in_orar_sala && <Insigna>pe orarul sălii</Insigna>}
                    {(r.in_calendar || r.in_orar_sala) &&
                      (r.public ? (
                        <Insigna ton="ok">public</Insigna>
                      ) : (
                        r.publicuri.map((p) => (
                          <Insigna key={`${p.tip}:${p.valoare}`} ton="avertisment">
                            {p.eticheta}
                          </Insigna>
                        ))
                      ))}
                  </span>
                </span>
                {r.id_eveniment ? (
                  <Insigna ton="info">de la un eveniment</Insigna>
                ) : (
                  <span className="flex gap-4 text-sm">
                    <button
                      type="button"
                      className="min-h-9 text-accent hover:text-accent-strong"
                      onClick={() => {
                        setF(dinRezervare(r))
                        setConflict(null)
                        window.scrollTo({ top: 0, behavior: 'smooth' })
                      }}
                    >
                      modifică
                    </button>
                    <button type="button" className="min-h-9 text-coral hover:text-ink" onClick={() => void sterge(r)}>
                      șterge
                    </button>
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Sectiune>
  )
}
