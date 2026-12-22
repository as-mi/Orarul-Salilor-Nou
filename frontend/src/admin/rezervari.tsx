import { useEffect, useMemo, useState } from 'react'
import { api } from '../lib/http'
import { Buton, INPUT, Mesaj } from './ui'
import { cuNumar, rezumatPublicuri, type TipPublic } from '../calendar/api'
import { useDepartamente, type Departament } from '../lib/departamente'

const ROL_VOLUNTAR = 'voluntar'

/* Piese comune pentru panourile „Săli și rezervări” și „Calendar ASMI”:
   căutarea unei săli libere într-un interval și alegerea grupurilor care văd ceva. */

export type Public = { tip: TipPublic; valoare: string }
export type OptiuniPublic = {
  ani: { valoare: string; eticheta: string }[]
  roluri: { valoare: string; eticheta: string }[]
  specializari?: { valoare: string; eticheta: string }[]
}

type SalaCautata = { id: number; nume: string; nr_locuri: number | null; blocata: boolean; libera: boolean; conflicte: string[] }

const fara = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

/* Intervalul în care se caută: null cât timp formularul nu are încă o dată și ore valide. */
export type CerereSala = { data: string; ora_inceput: string; ora_sfarsit: string; repeta_pana?: string | null; exclus?: number | null }

/* Sala aleasă + „Caută sală”: arată sălile fizice libere în interval (opțional și pe cele
   ocupate, cu motivul), filtrabile după nume; click pe una o alege. */
export function AlegeSala({ id, nume, cerere, onAlege }: {
  id: string
  /* numele sălii alese (din lista completă a paginii), ca să se vadă și fără căutare */
  nume: string | null
  cerere: CerereSala | null
  onAlege: (id: string, nume: string) => void
}) {
  const [deschis, setDeschis] = useState(!id)
  const [sali, setSali] = useState<SalaCautata[] | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const [filtru, setFiltru] = useState('')
  const [toate, setToate] = useState(false)
  const cheie = cerere
    ? new URLSearchParams(
        Object.entries(cerere)
          .filter(([, v]) => v != null && v !== '')
          .map(([k, v]) => [k, String(v)]),
      ).toString()
    : null

  useEffect(() => {
    if (!deschis || !cheie) return
    let activ = true
    setSali(null)
    setEroare(null)
    api
      .get<{ sali: SalaCautata[] }>(`/api/admin/sali-admin/libere?${cheie}`)
      .then((r) => activ && setSali(r.sali))
      .catch((e: Error) => activ && setEroare(e.message))
    return () => {
      activ = false
    }
  }, [deschis, cheie])

  const lista = useMemo(
    () => (sali ?? []).filter((s) => (toate || s.libera) && fara(s.nume).includes(fara(filtru.trim()))),
    [sali, toate, filtru],
  )
  const libere = (sali ?? []).filter((s) => s.libera).length
  const aleasa = sali?.find((s) => String(s.id) === id)

  return (
    <div className="space-y-2">
      <div className="flex gap-2">
        <div className={`${INPUT} flex items-center justify-between gap-2`} aria-live="polite">
          {id ? <span className="truncate">{nume ?? `sala #${id}`}</span> : <span className="text-ink-muted/70">nicio sală aleasă</span>}
          {aleasa && !aleasa.libera && <span className="shrink-0 text-xs text-coral">ocupată</span>}
        </div>
        <Buton onClick={() => setDeschis((x) => !x)} aria-expanded={deschis} className="shrink-0">
          {deschis ? 'Ascunde' : 'Caută sală'}
        </Buton>
      </div>

      {deschis && (
        <div className="pixel-frame-flat space-y-3 bg-canvas p-3">
          {!cerere ? (
            <p className="text-sm text-ink-muted">Alege întâi data și un interval valid (ora de început înaintea celei de sfârșit).</p>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-3">
                <input
                  className={`${INPUT} max-w-xs bg-surface`}
                  placeholder="filtrează după nume…"
                  aria-label="Filtrează sălile"
                  value={filtru}
                  onChange={(e) => setFiltru(e.target.value)}
                />
                <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
                  <input type="checkbox" className="h-4 w-4 accent-[var(--color-accent)]" checked={toate} onChange={(e) => setToate(e.target.checked)} />
                  arată și sălile ocupate
                </label>
                {sali && (
                  <span className="text-xs text-ink-muted md:ml-auto">
                    {libere} libere din {sali.length}
                    {cerere.repeta_pana ? ', în toate săptămânile' : ''}
                  </span>
                )}
              </div>
              {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
              {!sali && !eroare && <p className="font-mono text-sm text-ink-muted">se caută…</p>}
              {sali && lista.length === 0 && <p className="text-sm text-ink-muted">Nicio sală {toate ? 'găsită' : 'liberă'}.</p>}
              {sali && lista.length > 0 && (
                <ul className="grid max-h-72 grid-cols-2 gap-1 overflow-y-auto sm:grid-cols-3 lg:grid-cols-4">
                  {lista.map((s) => {
                    const ales = String(s.id) === id
                    return (
                      <li key={s.id}>
                        <button
                          type="button"
                          aria-pressed={ales}
                          title={s.libera ? undefined : `Ocupată: ${s.conflicte.join('; ')}`}
                          onClick={() => {
                            onAlege(String(s.id), s.nume)
                            setDeschis(false)
                          }}
                          className={`flex min-h-11 w-full items-center gap-2 px-2.5 py-1.5 text-left ${
                            ales ? 'bg-navy text-accent-strong' : 'bg-surface text-ink hover:bg-surface-2'
                          }`}
                        >
                          <span aria-hidden="true" className={`h-2 w-2 shrink-0 ${s.libera ? 'bg-grass' : 'bg-coral'}`} />
                          <span className="min-w-0 flex-1 truncate text-sm">{s.nume}</span>
                          {s.nr_locuri != null && <span className="shrink-0 font-mono text-xs text-ink-muted">{s.nr_locuri} loc.</span>}
                          {s.blocata && <span className="shrink-0 text-[0.65rem] text-coral">blocată</span>}
                          {!s.libera && <span className="shrink-0 text-[0.65rem] text-coral">ocupată</span>}
                        </button>
                      </li>
                    )
                  })}
                </ul>
              )}
            </>
          )}
        </div>
      )}
    </div>
  )
}

const TIPURI_STUDENTI: TipPublic[] = ['studenti', 'an', 'terminal', 'spec']

/* Rezumatul publicurilor alese, cu etichetele din opțiunile formularului. */
export function rezumatPublic(publicuri: Public[], o: OptiuniPublic, departamente?: Departament[] | null): string {
  const eticheta = (p: Public) =>
    p.tip === 'an'
      ? (o.ani.find((a) => a.valoare === p.valoare)?.eticheta ?? p.valoare)
      : p.tip === 'spec'
        ? (o.specializari?.find((s) => s.valoare === p.valoare)?.eticheta ?? p.valoare)
        : p.tip === 'rol'
          ? (o.roluri.find((r) => r.valoare === p.valoare)?.eticheta ?? `rolul „${p.valoare}”`)
          : p.tip === 'terminal'
            ? 'An terminal'
            : ''
  return rezumatPublicuri(publicuri.map((p) => ({ ...p, eticheta: eticheta(p) })), departamente)
}

type Acoperire = { conturi: number; total: number; fara_grupa: number }
const nr = (n: number) => n.toLocaleString('ro-RO')

/* Câte conturi din Orar ar vedea ce s-a ales (cerut după o pauză scurtă de la ultima schimbare). */
function useAcoperire(estePublic: boolean, publicuri: Public[]) {
  const [a, setA] = useState<Acoperire | null>(null)
  const cheie = JSON.stringify([estePublic, publicuri])
  useEffect(() => {
    if (!estePublic && publicuri.length === 0) {
      setA(null)
      return
    }
    let anulat = false
    const t = window.setTimeout(() => {
      api
        .post<Acoperire>('/api/admin/calendar/acoperire', { public: estePublic, publicuri })
        .then((r) => !anulat && setA(r))
        .catch(() => !anulat && setA(null))
    }, 350)
    return () => {
      anulat = true
      window.clearTimeout(t)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cheie])
  return a
}

/* „Cine vede”: toată lumea, sau grupuri anume (studenții, filtrați pe an și specializare,
   rolurile ASMI din SSO, toți cei conectați). Publicurile se adună: îl vede oricine se
   potrivește cu cel puțin unul. */
export function CinePoateVedea({ public: estePublic, publicuri, onPublic, onPublicuri, o, nume, ce }: {
  public: boolean
  publicuri: Public[]
  onPublic: (v: boolean) => void
  onPublicuri: (p: Public[]) => void
  o: OptiuniPublic
  /* numele grupului de radio-uri (unic pe pagină) */
  nume: string
  ce: string
}) {
  const [rolNou, setRolNou] = useState('')
  const acoperire = useAcoperire(estePublic, publicuri)
  const departamente = useDepartamente()
  const are = (p: Public) => publicuri.some((x) => x.tip === p.tip && x.valoare === p.valoare)
  const comuta = (p: Public) =>
    onPublicuri(are(p) ? publicuri.filter((x) => !(x.tip === p.tip && x.valoare === p.valoare)) : [...publicuri, p])
  const fara = (tipuri: TipPublic[]) => publicuri.filter((x) => !tipuri.includes(x.tip))
  const studenti = publicuri.some((p) => TIPURI_STUDENTI.includes(p.tip))
  const comutaFiltru = (p: Public) => {
    const rest = are(p) ? publicuri.filter((x) => !(x.tip === p.tip && x.valoare === p.valoare)) : [...publicuri, p]
    onPublicuri(rest.some((x) => x.tip === 'studenti') ? rest : [...rest, { tip: 'studenti', valoare: '' }])
  }
  // „voluntar” stă la „Voluntari”, lângă departamente
  const roluriAfisate = [
    ...o.roluri.filter((r) => r.valoare !== ROL_VOLUNTAR),
    ...publicuri
      .filter((p) => p.tip === 'rol' && p.valoare !== ROL_VOLUNTAR && !o.roluri.some((r) => r.valoare === p.valoare))
      .map((p) => ({ valoare: p.valoare, eticheta: p.valoare })),
  ]
  const cardRadio = (activ: boolean) =>
    `flex flex-1 cursor-pointer items-start gap-3 p-3 text-left ${activ ? 'pixel-frame-flat bg-surface-2 [--px-c:var(--color-accent)]' : 'bg-canvas text-ink-muted hover:text-ink'}`
  const radio = 'mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-accent)]'
  const ani = publicuri.filter((p) => p.tip === 'an' || p.tip === 'terminal')
  const specializari = publicuri.filter((p) => p.tip === 'spec')
  const rezumat = rezumatPublic(publicuri, o, departamente)

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row">
        <label className={cardRadio(estePublic)}>
          <input type="radio" name={nume} className={radio} checked={estePublic} onChange={() => onPublic(true)} />
          <span>
            <span className="block text-sm font-semibold text-ink">Toată lumea</span>
            <span className="block text-xs">Oricine deschide calendarul, și fără cont.</span>
          </span>
        </label>
        <label className={cardRadio(!estePublic)}>
          <input type="radio" name={nume} className={radio} checked={!estePublic} onChange={() => onPublic(false)} />
          <span>
            <span className="block text-sm font-semibold text-ink">Doar anumite grupuri</span>
            <span className="block text-xs">Studenți (pe ani și specializări), voluntari, CDDD…</span>
          </span>
        </label>
      </div>

      {!estePublic && (
        <div className="pixel-frame-flat space-y-4 bg-canvas p-3">
          <div className="space-y-3">
            <Bife
              titlu="Studenți"
              optiuni={[{ p: { tip: 'studenti', valoare: '' }, t: 'Studenții facultății' }]}
              are={() => studenti}
              comuta={() => onPublicuri(studenti ? fara(TIPURI_STUDENTI) : [...publicuri, { tip: 'studenti', valoare: '' }])}
            />
            {studenti && (
              <div className="space-y-3 bg-canvas p-3">
                <Bife
                  titlu="Anul"
                  optiuni={[
                    { p: { tip: 'studenti', valoare: '*ani' }, t: 'Toți anii' },
                    ...o.ani.map((a) => ({ p: { tip: 'an' as const, valoare: a.valoare }, t: a.eticheta })),
                    { p: { tip: 'terminal', valoare: '' }, t: 'An terminal' },
                  ]}
                  are={(p) => (p.valoare === '*ani' ? ani.length === 0 : are(p))}
                  comuta={(p) => (p.valoare === '*ani' ? onPublicuri(fara(['an', 'terminal'])) : comutaFiltru(p))}
                />
                {(o.specializari?.length ?? 0) > 0 && (
                  <Bife
                    titlu="Specializarea"
                    optiuni={[
                      { p: { tip: 'studenti', valoare: '*spec' }, t: 'Toate' },
                      ...(o.specializari ?? []).map((s) => ({ p: { tip: 'spec' as const, valoare: s.valoare }, t: s.eticheta })),
                    ]}
                    are={(p) => (p.valoare === '*spec' ? specializari.length === 0 : are(p))}
                    comuta={(p) => (p.valoare === '*spec' ? onPublicuri(fara(['spec'])) : comutaFiltru(p))}
                  />
                )}
                <p className="text-xs text-ink-muted">Anul și specializarea se iau din grupa aleasă de student în „Orarul meu”.</p>
              </div>
            )}
          </div>

          <div>
            <Bife
              titlu="Voluntari"
              optiuni={[
                { p: { tip: 'rol', valoare: ROL_VOLUNTAR }, t: 'Toți voluntarii' },
                ...(departamente ?? [])
                  .filter((d) => d.activ || are({ tip: 'dep', valoare: d.cheie }))
                  .map((d) => ({ p: { tip: 'dep' as const, valoare: d.cheie }, t: d.nume, culoare: d.culoare })),
              ]}
              are={are}
              comuta={comuta}
            />
            {publicuri.some((p) => p.tip === 'dep') && (
              <p className="mt-1.5 text-xs text-ink-muted">Pe lângă membrii departamentului, îl văd și voluntarii care i-au făcut trainingul.</p>
            )}
          </div>

          <Bife
            titlu="Grupuri ASMI (din contul ASMI)"
            optiuni={roluriAfisate.map((r) => ({ p: { tip: 'rol' as const, valoare: r.valoare }, t: r.eticheta }))}
            are={are}
            comuta={comuta}
          />

          <div>
            <Bife titlu="Altele" optiuni={[{ p: { tip: 'conectati', valoare: '' }, t: 'Toți cei conectați' }]} are={are} comuta={comuta} />
            <div className="mt-2 flex gap-2">
              <input className={INPUT} value={rolNou} onChange={(e) => setRolNou(e.target.value)} placeholder="alt rol din Keycloak" aria-label="Alt rol" maxLength={60} />
              <Buton
                disabled={!rolNou.trim()}
                onClick={() => {
                  const p = { tip: 'rol' as const, valoare: rolNou.trim() }
                  if (!are(p)) comuta(p)
                  setRolNou('')
                }}
              >
                Adaugă
              </Buton>
            </div>
          </div>
          {publicuri.length === 0 && <p className="text-xs text-coral">Alege cel puțin un grup care să vadă {ce}.</p>}
        </div>
      )}

      <div className="text-sm" aria-live="polite">
        {estePublic ? (
          <p className="text-ink-muted">Îl vede oricine, și vizitatorii fără cont.</p>
        ) : (
          rezumat && (
            <p className="text-ink">
              <span className="text-ink-muted">Îl văd: </span>
              {rezumat}.
            </p>
          )
        )}
        {acoperire && !estePublic && (
          <p className="mt-1 text-xs text-ink-muted">
            ≈ {nr(acoperire.conturi)} din {cuNumar(acoperire.total, 'cont', 'conturi')} din Orar (după rolurile de la ultima conectare și grupa din „Orarul meu”).
            {acoperire.fara_grupa > 0 && (
              <span className="text-gold">
                {' '}
                {acoperire.fara_grupa === 1
                  ? 'Încă un student nu și-a ales grupa, deci nu-l vede până nu o alege.'
                  : `Încă ${cuNumar(acoperire.fara_grupa, 'student', 'studenți')} nu și-au ales grupa, deci nu-l văd până nu o aleg.`}
              </span>
            )}
          </p>
        )}
      </div>
    </div>
  )
}

function Bife({ titlu, optiuni, are, comuta }: {
  titlu: string
  optiuni: { p: Public; t: string; culoare?: string }[]
  are: (p: Public) => boolean
  comuta: (p: Public) => void
}) {
  if (optiuni.length === 0) return null
  return (
    <div>
      <div className="mb-1.5 text-xs text-ink-muted">{titlu}</div>
      <div className="flex flex-wrap gap-2">
        {optiuni.map(({ p, t, culoare }) => {
          const on = are(p)
          return (
            <button
              key={`${p.tip}:${p.valoare}`}
              type="button"
              aria-pressed={on}
              onClick={() => comuta(p)}
              className={`inline-flex min-h-9 items-center gap-2 px-3 text-sm ${
                on ? 'pixel-frame-flat bg-accent text-void [--px-c:var(--color-accent-strong)]' : 'bg-surface-2 text-ink-muted hover:text-ink'
              }`}
            >
              {culoare && <span aria-hidden="true" className="h-2.5 w-2.5 shrink-0 outline-1 outline-void/40" style={{ background: culoare }} />}
              {t}
            </button>
          )
        })}
      </div>
    </div>
  )
}
