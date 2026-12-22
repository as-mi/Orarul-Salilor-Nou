import { useMemo, useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { TrashIcon } from '../../components/icons'
import { URL_ADMIN, type MateriiOrar, type Pozitie, type Pozitii as PozitiiRaspuns } from '../../tutoriate/api'

/* Pozițiile deschise ale campaniei: materiile din orarul semestrului pentru care se caută tutori,
   cu numărul de tutoriate, seriile țintă și pragul de acoperire (care se poate doar coborî, cu motiv). */

const fara = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const bifa = 'h-4 w-4 accent-[var(--color-accent)]'

function CardPozitie({ p, seriiPosibile, onSchimbat }: { p: Pozitie; seriiPosibile: string[]; onSchimbat: () => void }) {
  const [eroare, setEroare] = useState<string | null>(null)
  const [prag, setPrag] = useState(p.prag_override !== null ? String(p.prag_override) : '')
  const [motiv, setMotiv] = useState(p.motiv_prag ?? '')
  const [coboara, setCoboara] = useState(p.prag_override !== null)

  const salveaza = async (corp: Record<string, unknown>) => {
    try {
      await api.put<Pozitie>(`${URL_ADMIN}/pozitii/${p.id}`, corp)
      setEroare(null)
      onSchimbat()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }
  const sterge = async () => {
    if (!confirm(`Ștergi poziția ${p.materie} (${p.specializare}, anul ${p.an_studiu})?`)) return
    try {
      await api.del(`${URL_ADMIN}/pozitii/${p.id}`)
      onSchimbat()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }
  const comutaSeria = (serie: string) => {
    const nou = p.serii.includes(serie) ? p.serii.filter((x) => x !== serie) : [...p.serii, serie]
    void salveaza({ serii: nou })
  }

  return (
    <li className="space-y-3 bg-surface-2 p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="font-semibold text-ink">{p.materie}</div>
          <div className="text-xs text-ink-muted">
            {p.specializare}, anul {p.an_studiu} ·{' '}
            {p.nr_tutoriate} {p.nr_tutoriate === 1 ? 'tutoriat' : 'tutoriate'} ·{' '}
            <span className={p.nr_tutori === 0 ? 'text-coral' : ''}>
              {p.nr_tutori} {p.nr_tutori === 1 ? 'candidat' : 'candidați'}
            </span>
          </div>
          {p.nr_tutori === 0 && <div className="text-xs text-coral">Niciun tutor acceptat nu poate ține materia încă.</div>}
        </div>
        <div className="flex items-center gap-2">
          <Insigna ton={p.prag_override !== null ? 'avertisment' : 'info'}>prag {p.prag}%</Insigna>
          <button
            type="button"
            onClick={() => void sterge()}
            className="flex h-11 w-11 items-center justify-center text-ink-muted hover:text-coral"
            aria-label={`Șterge poziția ${p.materie}`}
          >
            <TrashIcon className="h-4 w-4" />
          </button>
        </div>
      </div>
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="w-32">
          <Camp eticheta="Tutoriate">
            <select className={INPUT} value={p.nr_tutoriate} onChange={(e) => void salveaza({ nr_tutoriate: Number(e.target.value) })}>
              {Array.from({ length: Math.max(p.max_tutoriate, p.nr_tutoriate) }, (_, i) => i + 1).map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </Camp>
        </div>
        <fieldset className="min-w-0">
          <legend className="mb-1.5 text-xs font-semibold text-ink">Seriile țintă</legend>
          <div className="flex min-h-11 flex-wrap items-center gap-x-4 gap-y-2 text-sm text-ink">
            {seriiPosibile.map((serie) => (
              <label key={serie} className="flex items-center gap-2">
                <input type="checkbox" className={bifa} checked={p.serii.includes(serie)} onChange={() => comutaSeria(serie)} />
                Seria {serie}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            className={bifa}
            checked={coboara}
            onChange={(e) => {
              setCoboara(e.target.checked)
              if (!e.target.checked && p.prag_override !== null) void salveaza({ prag_override: null })
            }}
          />
          Coboară pragul
        </label>
      </div>
      {coboara && (
        <div className="flex flex-wrap items-end gap-3">
          <div className="w-28">
            <Camp eticheta="Prag (%)">
              <input type="number" min={0} max={100} className={INPUT} value={prag} onChange={(e) => setPrag(e.target.value)} />
            </Camp>
          </div>
          <div className="min-w-0 flex-1 basis-64">
            <Camp eticheta="Motiv (obligatoriu)">
              <input className={INPUT} value={motiv} maxLength={500} onChange={(e) => setMotiv(e.target.value)} />
            </Camp>
          </div>
          <Buton
            varianta="primar"
            disabled={prag === '' || !motiv.trim()}
            onClick={() => void salveaza({ prag_override: Number(prag), motiv_prag: motiv })}
          >
            Salvează pragul
          </Buton>
        </div>
      )}
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
    </li>
  )
}

export function Pozitii({ cid, onSchimbat }: { cid: number; onSchimbat: () => void }) {
  const pozitii = useApi<PozitiiRaspuns>(`${URL_ADMIN}/campanie/${cid}/pozitii`)
  const materii = useApi<MateriiOrar>(`${URL_ADMIN}/campanie/${cid}/materii`)
  const [filtru, setFiltru] = useState('')
  const [eroare, setEroare] = useState<string | null>(null)

  const reincarca = () => {
    pozitii.reincarca()
    materii.reincarca()
    onSchimbat()
  }

  const grupuri = useMemo(() => {
    const q = fara(filtru.trim())
    const m = new Map<string, MateriiOrar['materii']>()
    for (const x of materii.data?.materii ?? []) {
      if (q && !fara(`${x.materie} ${x.specializare}`).includes(q)) continue
      const cheie = `${x.specializare} · anul ${x.an_studiu}`
      m.set(cheie, [...(m.get(cheie) ?? []), x])
    }
    return [...m.entries()]
  }, [materii.data, filtru])

  const seriiDin = (p: Pozitie) =>
    materii.data?.materii.find((m) => m.id_pozitie === p.id)?.serii ?? p.serii

  const deschide = async (m: MateriiOrar['materii'][number]) => {
    try {
      await api.post(`${URL_ADMIN}/campanie/${cid}/pozitii`, { id_materie: m.id_materie, specializare: m.specializare, an_studiu: m.an_studiu })
      setEroare(null)
      reincarca()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  return (
    <>
      <Sectiune titlu={`Poziții deschise${pozitii.data ? ` · ${pozitii.data.pozitii.length}` : ''}`}>
        {pozitii.eroare && <Mesaj ton="eroare">{pozitii.eroare}</Mesaj>}
        {!pozitii.data ? (
          <SeIncarca />
        ) : pozitii.data.pozitii.length === 0 ? (
          <p className="text-sm text-ink-muted">Nicio poziție deschisă. Alege materiile din orarul semestrului, mai jos.</p>
        ) : (
          <ul className="space-y-3">
            {pozitii.data.pozitii.map((p) => (
              <CardPozitie key={p.id} p={p} seriiPosibile={seriiDin(p)} onSchimbat={reincarca} />
            ))}
          </ul>
        )}
      </Sectiune>

      <Sectiune titlu="Materii din orarul semestrului">
        <div className="space-y-4">
          <label className="block max-w-sm">
            <span className="sr-only">Caută o materie</span>
            <input className={INPUT} placeholder="caută o materie…" value={filtru} onChange={(e) => setFiltru(e.target.value)} />
          </label>
          {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
          {materii.eroare && <Mesaj ton="eroare">{materii.eroare}</Mesaj>}
          {!materii.data ? (
            <SeIncarca />
          ) : materii.data.materii.length === 0 ? (
            <p className="text-sm text-ink-muted">Semestrul campaniei nu are încă un orar încărcat.</p>
          ) : grupuri.length === 0 ? (
            <p className="text-sm text-ink-muted">Nimic nu se potrivește căutării.</p>
          ) : (
            grupuri.map(([titlu, lista]) => (
              <div key={titlu}>
                <h3 className="hud mb-2 text-gold">{titlu}</h3>
                <ul className="grid gap-1 md:grid-cols-2">
                  {lista.map((m) => (
                    <li key={`${m.id_materie}-${m.specializare}-${m.an_studiu}`} className="flex min-h-11 items-center gap-3 bg-canvas px-3 py-1.5">
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm text-ink">{m.materie}</span>
                        <span className="block text-xs text-ink-muted">seriile {m.serii.join(', ')}</span>
                      </span>
                      {m.id_pozitie !== null ? (
                        <Insigna ton="ok">deschisă</Insigna>
                      ) : (
                        <Buton onClick={() => void deschide(m)}>Deschide</Buton>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            ))
          )}
        </div>
      </Sectiune>
    </>
  )
}
