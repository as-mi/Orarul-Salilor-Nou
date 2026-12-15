import { useEffect, useMemo, useState } from 'react'
import { api } from '../lib/http'
import { Buton, INPUT, Mesaj } from './ui'
import type { TipPublic } from '../calendar/api'

/* Piese comune pentru panourile „Săli și rezervări” și „Calendar ASMI”:
   căutarea unei săli libere într-un interval și alegerea grupurilor care văd ceva. */

export type Public = { tip: TipPublic; valoare: string }
export type OptiuniPublic = { ani: { valoare: string; eticheta: string }[]; roluri: { valoare: string; eticheta: string }[] }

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
                          className={`flex min-h-11 w-full items-center gap-2 border-l-[3px] px-2.5 py-1.5 text-left ${
                            s.libera ? 'border-grass' : 'border-coral'
                          } ${ales ? 'bg-navy text-accent-strong' : 'bg-surface text-ink hover:bg-surface-2'}`}
                        >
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

/* „Cine vede”: public (toată lumea) sau privat, cu grupurile bifate. */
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
  const radio = 'h-4 w-4 accent-[var(--color-accent)]'
  const are = (p: Public) => publicuri.some((x) => x.tip === p.tip && x.valoare === p.valoare)
  const comuta = (p: Public) =>
    onPublicuri(are(p) ? publicuri.filter((x) => !(x.tip === p.tip && x.valoare === p.valoare)) : [...publicuri, p])
  const roluriAfisate = [
    ...o.roluri,
    ...publicuri
      .filter((p) => p.tip === 'rol' && !o.roluri.some((r) => r.valoare === p.valoare))
      .map((p) => ({ valoare: p.valoare, eticheta: p.valoare })),
  ]

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-4 text-sm">
        <label className="flex items-center gap-2">
          <input type="radio" name={nume} className={radio} checked={estePublic} onChange={() => onPublic(true)} />
          Public: toată lumea
        </label>
        <label className="flex items-center gap-2">
          <input type="radio" name={nume} className={radio} checked={!estePublic} onChange={() => onPublic(false)} />
          Privat: doar grupurile alese
        </label>
      </div>
      {!estePublic && (
        <div className="pixel-frame-flat space-y-3 bg-canvas p-3">
          <Bife
            titlu="General"
            optiuni={[
              { p: { tip: 'conectati', valoare: '' }, t: 'Toți cei conectați' },
              { p: { tip: 'terminal', valoare: '' }, t: 'Studenții din an terminal' },
            ]}
            are={are}
            comuta={comuta}
          />
          <Bife titlu="An de studiu" optiuni={o.ani.map((a) => ({ p: { tip: 'an' as const, valoare: a.valoare }, t: a.eticheta }))} are={are} comuta={comuta} />
          <Bife
            titlu="Roluri din contul ASMI"
            optiuni={roluriAfisate.map((r) => ({ p: { tip: 'rol' as const, valoare: r.valoare }, t: r.eticheta }))}
            are={are}
            comuta={comuta}
          />
          <div className="flex gap-2">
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
          {publicuri.length === 0 && <p className="text-xs text-coral">Bifează cel puțin un grup care să vadă {ce}.</p>}
          <p className="text-xs text-ink-muted">Anul de studiu și „an terminal” se iau din grupa salvată de student în „Orarul meu”.</p>
        </div>
      )}
    </div>
  )
}

function Bife({ titlu, optiuni, are, comuta }: {
  titlu: string
  optiuni: { p: Public; t: string }[]
  are: (p: Public) => boolean
  comuta: (p: Public) => void
}) {
  if (optiuni.length === 0) return null
  return (
    <div>
      <div className="mb-1.5 text-xs text-ink-muted">{titlu}</div>
      <div className="flex flex-wrap gap-2">
        {optiuni.map(({ p, t }) => {
          const on = are(p)
          return (
            <button
              key={`${p.tip}:${p.valoare}`}
              type="button"
              aria-pressed={on}
              onClick={() => comuta(p)}
              className={`inline-flex min-h-9 items-center px-3 text-sm ${
                on ? 'pixel-frame-flat bg-accent text-void [--px-c:var(--color-accent-strong)]' : 'bg-surface-2 text-ink-muted hover:text-ink'
              }`}
            >
              {t}
            </button>
          )
        })}
      </div>
    </div>
  )
}
