import { useEffect, useState } from 'react'
import { api } from '../api'
import { Buton, INPUT, Mesaj, Sectiune } from '../ui'
import type { ElementNomenclator, FelNomenclator } from './api'

const URL = (fel: FelNomenclator) => `/api/admin/generator/nomenclator/${fel}`

export const ETICHETE_FEL: Record<FelNomenclator, { titlu: string; unul: string }> = {
  materii: { titlu: 'Discipline', unul: 'disciplina' },
  sali: { titlu: 'Săli', unul: 'sala' },
  profesori: { titlu: 'Profesori', unul: 'profesorul' },
}

/* Caută în nomenclator pe măsură ce scrii; dacă nu găsește, oferă „creează”. Serverul nu
   dublează: un nume echivalent (diacritice, ordinea numelor) întoarce elementul existent. */
export function AlegeNomenclator({
  fel,
  ales,
  onAlege,
  eticheta,
}: {
  fel: FelNomenclator
  ales: ElementNomenclator | null
  onAlege: (x: ElementNomenclator | null) => void
  eticheta: string
}) {
  const [text, setText] = useState('')
  const [rezultate, setRezultate] = useState<ElementNomenclator[]>([])
  const [deschis, setDeschis] = useState(false)
  const [nota, setNota] = useState<string | null>(null)

  useEffect(() => {
    if (!deschis) return
    const t = setTimeout(() => {
      api
        .get<ElementNomenclator[]>(`${URL(fel)}?q=${encodeURIComponent(text)}`)
        .then((r) => setRezultate(r.slice(0, 12)))
        .catch(() => setRezultate([]))
    }, 150)
    return () => clearTimeout(t)
  }, [text, fel, deschis])

  const creeaza = async () => {
    const x = await api.post<ElementNomenclator>(URL(fel), { nume: text.trim() })
    setNota(x.existent ? `„${x.nume}” exista deja: a fost folosit acela.` : null)
    onAlege(x)
    setDeschis(false)
    setText('')
  }

  if (ales)
    return (
      <div>
        <div className="flex min-h-11 items-center justify-between gap-2 bg-canvas px-3 text-sm">
          <span className="truncate text-ink">{ales.nume}</span>
          <button
            type="button"
            className="min-h-10 px-2 text-xs text-accent hover:text-gold"
            aria-label={`Schimbă ${eticheta}`}
            onClick={() => onAlege(null)}
          >
            schimbă
          </button>
        </div>
        {nota && <p className="mt-1 text-xs text-gold">{nota}</p>}
      </div>
    )

  const exact = rezultate.some((r) => r.nume.toLowerCase() === text.trim().toLowerCase())
  return (
    <div className="relative">
      <input
        className={INPUT}
        aria-label={eticheta}
        placeholder="caută sau scrie un nume nou…"
        value={text}
        onFocus={() => setDeschis(true)}
        onBlur={() => setTimeout(() => setDeschis(false), 150)}
        onChange={(e) => setText(e.target.value)}
      />
      {deschis && (rezultate.length > 0 || text.trim()) && (
        <ul className="pixel-frame-flat absolute z-20 mt-1 max-h-72 w-full overflow-y-auto bg-surface">
          {rezultate.map((r) => (
            <li key={r.id}>
              <button
                type="button"
                className="flex min-h-10 w-full items-center justify-between gap-2 px-3 text-left text-sm text-ink hover:bg-surface-2"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => {
                  onAlege(r)
                  setDeschis(false)
                  setText('')
                }}
              >
                <span className="truncate">{r.nume}</span>
                {r.detaliu && <span className="truncate text-xs text-ink-muted">{r.detaliu}</span>}
              </button>
            </li>
          ))}
          {text.trim() && !exact && (
            <li>
              <button
                type="button"
                className="min-h-10 w-full px-3 text-left text-sm text-accent hover:bg-surface-2"
                onMouseDown={(e) => e.preventDefault()}
                onClick={creeaza}
              >
                + creează „{text.trim()}”
              </button>
            </li>
          )}
        </ul>
      )}
    </div>
  )
}

/* Nomenclatoarele comune tuturor campaniilor: se adaugă doar ce lipsește, se șterge doar ce
   nu e folosit nicăieri. */
export function Nomenclatoare() {
  const [fel, setFel] = useState<FelNomenclator>('materii')
  const [q, setQ] = useState('')
  const [lista, setLista] = useState<ElementNomenclator[] | null>(null)
  const [nou, setNou] = useState('')
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare' | 'avertisment'; text: string } | null>(null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    let anulat = false
    api
      .get<ElementNomenclator[]>(`${URL(fel)}?q=${encodeURIComponent(q)}`)
      .then((r) => !anulat && setLista(r))
      .catch((e) => !anulat && setMesaj({ ton: 'eroare', text: (e as Error).message }))
    return () => {
      anulat = true
    }
  }, [fel, q, tick])

  const adauga = async () => {
    if (!nou.trim()) return
    try {
      const x = await api.post<ElementNomenclator>(URL(fel), { nume: nou.trim() })
      setMesaj(
        x.existent
          ? { ton: 'avertisment', text: `„${x.nume}” există deja; nu s-a creat altul.` }
          : { ton: 'ok', text: `Adăugat: ${x.nume}.` },
      )
      setNou('')
      setTick((t) => t + 1)
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const sterge = async (x: ElementNomenclator) => {
    if (!window.confirm(`Ștergi ${ETICHETE_FEL[fel].unul} „${x.nume}”?`)) return
    try {
      await api.del(`${URL(fel)}/${x.id}`)
      setTick((t) => t + 1)
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  return (
    <Sectiune titlu="Discipline, săli, profesori">
      <p className="mb-4 text-sm text-ink-muted">
        Sunt comune tuturor campaniilor. Caută înainte să adaugi: numele echivalente (fără diacritice, alt ordin al
        numelor) nu creează dubluri.
      </p>
      <div role="tablist" aria-label="Nomenclator" className="mb-4 flex flex-wrap gap-2">
        {(Object.keys(ETICHETE_FEL) as FelNomenclator[]).map((f) => (
          <button
            key={f}
            type="button"
            role="tab"
            aria-selected={fel === f}
            onClick={() => {
              setFel(f)
              setLista(null)
            }}
            className={`min-h-11 px-4 text-sm ${fel === f ? 'bg-accent text-void' : 'bg-surface-2 text-ink-muted hover:text-ink'}`}
          >
            {ETICHETE_FEL[f].titlu}
          </button>
        ))}
      </div>
      {mesaj && (
        <div className="mb-4">
          <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>
        </div>
      )}
      <div className="mb-4 grid gap-3 sm:grid-cols-2">
        <input className={INPUT} placeholder="caută…" aria-label="Caută" value={q} onChange={(e) => setQ(e.target.value)} />
        <div className="flex gap-2">
          <input
            className={INPUT}
            placeholder={`${ETICHETE_FEL[fel].unul} nouă / nou`}
            aria-label={`Adaugă ${ETICHETE_FEL[fel].unul}`}
            value={nou}
            onChange={(e) => setNou(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && adauga()}
          />
          <Buton onClick={adauga}>Adaugă</Buton>
        </div>
      </div>
      <ul className="grid max-h-80 gap-x-4 overflow-y-auto sm:grid-cols-2 lg:grid-cols-3">
        {(lista ?? []).map((x) => (
          <li key={x.id} className="flex min-h-10 items-center justify-between gap-2 border-b border-line/40 text-sm">
            <span className="truncate text-ink">
              {x.nume} {x.detaliu && <span className="text-xs text-ink-muted">{x.detaliu}</span>}
            </span>
            <button
              type="button"
              className="min-h-10 shrink-0 px-2 text-xs text-ink-muted hover:text-coral"
              aria-label={`Șterge ${x.nume}`}
              onClick={() => sterge(x)}
            >
              ✕
            </button>
          </li>
        ))}
      </ul>
    </Sectiune>
  )
}
