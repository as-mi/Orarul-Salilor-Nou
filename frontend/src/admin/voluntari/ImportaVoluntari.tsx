import { useEffect, useRef, useState } from 'react'
import { CheckIcon, CloseIcon, UploadIcon } from '../../components/icons'
import { cuNumar } from '../../calendar/api'
import type { Departament } from '../../lib/departamente'
import { api } from '../../lib/http'

/* „Importă departamentele” din „Voluntari”: o iconiță lângă căutare (ca la Calendarul ASMI), cu un
   meniu: modelul CSV (`email_asmi,departament`) și alegerea fișierului. Întâi se vede, rând cu rând,
   ce s-ar schimba, cu o bifă pe fiecare; ✓ aplică ce e bifat, ✗ renunță.
   Meniul se ancorează de rândul uneltelor (părintele cu `relative`). */

type Actiune = 'nou' | 'schimba' | 'la_fel' | 'presetat'
type RandCitit = {
  rand: number
  email: string
  nume: string | null
  departament: number
  de: number | null
  actiune: Actiune
}
type Raspuns = { randuri: RandCitit[]; erori: { rand: number; mesaj: string }[]; aplicate: number }

const URL_IMPORT = '/api/admin/voluntari/import'

function Dep({ d }: { d: Departament | undefined }) {
  if (!d) return <span className="text-ink-muted">—</span>
  return (
    <span className="inline-flex min-w-0 items-center gap-1.5 text-ink">
      <span aria-hidden="true" className="h-2.5 w-2.5 shrink-0" style={{ background: d.culoare }} />
      <span className="truncate">{d.nume}</span>
    </span>
  )
}

export function ImportaVoluntari({ departamente, onImportat }: { departamente: Departament[]; onImportat: () => void }) {
  const [deschis, setDeschis] = useState(false)
  const [fisier, setFisier] = useState<File | null>(null)
  const [citit, setCitit] = useState<Raspuns | null>(null)
  const [bifate, setBifate] = useState<Set<number>>(new Set())
  const [lucreaza, setLucreaza] = useState(false)
  const [eroare, setEroare] = useState<string | null>(null)
  const [gata, setGata] = useState<string | null>(null)
  const cutie = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const dep = (id: number | null) => departamente.find((d) => d.id === id)

  const reseteaza = () => {
    setFisier(null)
    setCitit(null)
    setEroare(null)
    if (input.current) input.current.value = ''
  }

  useEffect(() => {
    if (!deschis) return
    const afara = (e: MouseEvent) => {
      if (!lucreaza && cutie.current && !cutie.current.contains(e.target as Node)) setDeschis(false)
    }
    const tasta = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !lucreaza) setDeschis(false)
    }
    document.addEventListener('mousedown', afara)
    document.addEventListener('keydown', tasta)
    return () => {
      document.removeEventListener('mousedown', afara)
      document.removeEventListener('keydown', tasta)
    }
  }, [deschis, lucreaza])

  async function trimite(f: File, aplica: boolean) {
    setLucreaza(true)
    setEroare(null)
    try {
      const d = new FormData()
      d.append('fisier', f)
      d.append('aplica', aplica ? 'true' : 'false')
      if (aplica) d.append('alese', [...bifate].join(','))
      const r = await api.form<Raspuns>(URL_IMPORT, d)
      if (aplica) {
        setGata(r.aplicate ? `Gata: ${cuNumar(r.aplicate, 'schimbare', 'schimbări')}.` : 'Nu era nimic de schimbat.')
        reseteaza()
        onImportat()
      } else {
        setCitit(r)
        setBifate(new Set(r.randuri.filter((x) => x.actiune !== 'la_fel').map((x) => x.rand)))
      }
    } catch (e) {
      setEroare((e as Error).message)
      if (!aplica) setFisier(null)
    } finally {
      setLucreaza(false)
    }
  }

  const rand = 'flex min-h-11 w-full items-center gap-3 px-3 py-2 text-left hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none'
  const deSchimbat = citit?.randuri.filter((x) => x.actiune !== 'la_fel') ?? []
  const laFel = (citit?.randuri.length ?? 0) - deSchimbat.length
  const comuta = (n: number) =>
    setBifate((b) => {
      const nou = new Set(b)
      if (nou.has(n)) nou.delete(n)
      else nou.add(n)
      return nou
    })
  const toate = deSchimbat.length > 0 && deSchimbat.every((x) => bifate.has(x.rand))

  return (
    <div ref={cutie}>
      <button
        type="button"
        onClick={() => {
          setGata(null)
          setDeschis((d) => !d)
        }}
        aria-haspopup="dialog"
        aria-expanded={deschis}
        aria-label="Importă departamentele voluntarilor din CSV"
        title="Importă departamentele (CSV)"
        className={`pixel-frame pixel-press flex h-11 w-11 shrink-0 items-center justify-center bg-surface-2 hover:text-accent hover:[--px-c:var(--color-accent)] ${
          deschis ? 'text-accent [--px-c:var(--color-accent)]' : 'text-ink-muted'
        }`}
      >
        <UploadIcon className="h-4 w-4" />
      </button>

      {deschis && (
        <div role="dialog" aria-label="Importă departamentele" className="pixel-frame absolute inset-x-0 top-full z-30 mt-2 bg-surface p-1 sm:left-auto sm:w-[30rem]">
          <div className="px-3 pb-1 pt-2 text-xs font-semibold text-accent">Importă departamentele</div>

          {!citit && (
            <>
              <a href={`${URL_IMPORT}/model`} download className={rand}>
                <span className="w-4 shrink-0 text-center text-lg leading-none text-accent" aria-hidden="true">↓</span>
                <span>
                  <span className="block text-sm text-ink">Descarcă modelul</span>
                  <span className="block text-xs text-ink-muted">un CSV cu două coloane: email_asmi și departament</span>
                </span>
              </a>
              <input
                ref={input}
                id="importa-voluntari-fisier"
                type="file"
                accept=".csv,text/csv"
                className="sr-only"
                onChange={(e) => {
                  const f = e.target.files?.[0]
                  if (!f) return
                  setFisier(f)
                  setGata(null)
                  void trimite(f, false)
                }}
              />
              <label htmlFor="importa-voluntari-fisier" className={`${rand} cursor-pointer`}>
                <UploadIcon className="h-4 w-4 shrink-0 text-accent" />
                <span>
                  <span className="block text-sm text-ink">{lucreaza ? 'Se citește…' : 'Alege fișierul'}</span>
                  <span className="block text-xs text-ink-muted">departamentul după nume sau inițiale („Design & PR”, „HR”)</span>
                </span>
              </label>
            </>
          )}

          {citit && fisier && (
            <div className="space-y-3 px-3 py-2">
              <p className="break-all text-xs text-ink-muted">{fisier.name}</p>
              <p className="text-sm text-ink">
                {deSchimbat.length ? cuNumar(deSchimbat.length, 'schimbare', 'schimbări') : 'Nimic de schimbat'}
                {laFel > 0 && <span className="text-ink-muted"> · {laFel} la fel</span>}
                {citit.erori.length > 0 && <span className="text-coral"> · {citit.erori.length} cu greșeli</span>}
              </p>

              {deSchimbat.length > 1 && (
                <label className="flex min-h-9 cursor-pointer items-center gap-2 text-xs text-ink-muted">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-[var(--color-accent)]"
                    checked={toate}
                    onChange={() => setBifate(toate ? new Set() : new Set(deSchimbat.map((x) => x.rand)))}
                  />
                  toate
                </label>
              )}

              {(deSchimbat.length > 0 || citit.erori.length > 0) && (
                <ul className="max-h-72 space-y-1 overflow-y-auto overscroll-contain pr-1 text-xs">
                  {deSchimbat.map((x) => (
                    <li key={x.rand}>
                      <label className="flex cursor-pointer items-start gap-2.5 px-1 py-1.5 hover:bg-surface-2">
                        <input
                          type="checkbox"
                          className="mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-accent)]"
                          checked={bifate.has(x.rand)}
                          onChange={() => comuta(x.rand)}
                        />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-ink" title={x.email}>
                            {x.nume ?? x.email}
                          </span>
                          {x.nume && <span className="block truncate text-ink-muted">{x.email}</span>}
                          <span className="mt-0.5 flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5">
                            {x.actiune === 'schimba' && (
                              <>
                                <Dep d={dep(x.de)} />
                                <span aria-label="devine" className="text-ink-muted">→</span>
                              </>
                            )}
                            <Dep d={dep(x.departament)} />
                            <span className={x.actiune === 'presetat' ? 'text-gold' : 'text-ink-muted'}>
                              {x.actiune === 'nou' && '· nou'}
                              {x.actiune === 'presetat' && (x.de ? '· fără cont: înlocuiește presetarea' : '· fără cont: la prima conectare')}
                            </span>
                          </span>
                        </span>
                      </label>
                    </li>
                  ))}
                  {citit.erori.map((e) => (
                    <li key={`e${e.rand}`} className="px-1 py-1 text-coral">
                      <span className="font-mono">rândul {e.rand}</span>: {e.mesaj}
                    </li>
                  ))}
                </ul>
              )}

              <div className="flex items-center justify-end gap-2 border-t-2 border-line pt-3">
                <button
                  type="button"
                  disabled={lucreaza}
                  onClick={reseteaza}
                  aria-label="Renunță"
                  title="Renunță"
                  className="pixel-frame pixel-press flex h-11 w-11 items-center justify-center bg-surface-2 text-coral hover:[--px-c:var(--color-coral)] disabled:opacity-50"
                >
                  <CloseIcon className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  disabled={lucreaza || bifate.size === 0}
                  onClick={() => void trimite(fisier, true)}
                  aria-label={`Aplică ${cuNumar(bifate.size, 'schimbare', 'schimbări')}`}
                  title="Aplică schimbările bifate"
                  className="pixel-frame pixel-press flex h-11 items-center justify-center gap-2 bg-accent px-4 text-sm font-semibold text-void [--px-c:var(--color-accent-strong)] hover:bg-accent-strong disabled:opacity-50"
                >
                  <CheckIcon className="h-4 w-4" />
                  {lucreaza ? 'Se aplică…' : bifate.size}
                </button>
              </div>
            </div>
          )}

          {eroare && (
            <p role="alert" className="px-3 py-2 text-xs text-coral">
              {eroare}
            </p>
          )}
          {gata && (
            <p role="status" className="px-3 py-2 text-xs text-grass">
              {gata}
            </p>
          )}
        </div>
      )}
    </div>
  )
}
