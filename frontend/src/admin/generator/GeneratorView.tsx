import { useEffect, useState } from 'react'
import { useApi } from '../api'
import { AdminPage, Buton, Camp, INPUT, Mesaj, SeIncarca } from '../ui'
import type { PerioadaGen, Vocabular } from './api'
import { CampanieNoua } from './CampanieNoua'
import { Cerinte } from './Cerinte'
import { Disponibilitate } from './Disponibilitate'
import { Plan } from './Plan'
import { Pregatire } from './Pregatire'
import { Rulari } from './Rulari'
import { Structura } from './Structura'
import { Variante } from './Variante'

export type TabGen = 'structura' | 'plan' | 'pregatire' | 'disponibilitate' | 'cerinte' | 'rulari' | 'variante'

const TABURI: { id: TabGen; titlu: string }[] = [
  { id: 'structura', titlu: 'Structură' },
  { id: 'plan', titlu: 'Plan' },
  { id: 'pregatire', titlu: 'Pregătire' },
  { id: 'disponibilitate', titlu: 'Disponibilitate' },
  { id: 'cerinte', titlu: 'Cerințe' },
  { id: 'rulari', titlu: 'Rulări' },
  { id: 'variante', titlu: 'Variante' },
]

/* Generatorul de orare: campania (structura, planul, disponibilitatea), rulările din coadă și
   variantele rezultate. */
export function GeneratorView() {
  const { data: perioade, eroare, reincarca } = useApi<PerioadaGen[]>('/api/admin/generator/perioade')
  const { data: voc } = useApi<Vocabular>('/api/admin/generator/vocabular')
  const [pid, setPid] = useState<number | null>(null)
  const [tab, setTab] = useState<TabGen>('pregatire')
  const [varianta, setVarianta] = useState<number | null>(null)
  const [campanieNoua, setCampanieNoua] = useState(false)

  useEffect(() => {
    if (pid === null && perioade?.length) {
      setPid((perioade.find((p) => p.implicita) ?? perioade.find((p) => p.ore > 0) ?? perioade[0]).id)
    }
  }, [perioade, pid])

  const deschideVarianta = (id: number) => {
    setVarianta(id)
    setTab('variante')
  }

  return (
    <AdminPage
      lat
      titlu="Generator de orare"
      descriere="Orarul generat automat: fără suprapuneri, în disponibilitatea profesorilor, cu ferestre puține și o zi liberă pentru fiecare grupă (de preferat luni sau vineri). Rezultatele sunt variante; orarul public se schimbă doar la publicare."
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {campanieNoua && (
        <CampanieNoua
          onInchide={() => setCampanieNoua(false)}
          onCreata={(id) => {
            setCampanieNoua(false)
            reincarca()
            setPid(id)
            setVarianta(null)
            setTab('structura')
          }}
        />
      )}
      {!perioade || !voc ? (
        <SeIncarca />
      ) : perioade.length === 0 ? (
        <div className="space-y-4">
          <Mesaj ton="info">
            Nu există încă nicio campanie: creează una (de la zero sau din orarul trecut) sau încarcă un orar.
          </Mesaj>
          {!campanieNoua && (
            <Buton varianta="primar" onClick={() => setCampanieNoua(true)}>
              Campanie nouă
            </Buton>
          )}
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-72 max-w-full">
              <Camp eticheta="Campania (perioada)">
              <select
                className={INPUT}
                value={pid ?? ''}
                onChange={(e) => {
                  setPid(Number(e.target.value))
                  setVarianta(null)
                }}
              >
                {perioade.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.an}, semestrul {p.semestru}
                    {p.implicita ? ' (implicită)' : ''} · {p.cerinte} cerințe
                  </option>
                ))}
              </select>
              </Camp>
            </div>
            {!campanieNoua && <Buton onClick={() => setCampanieNoua(true)}>+ Campanie nouă</Buton>}
          </div>
          <div role="tablist" aria-label="Generator" className="flex flex-wrap gap-2">
            {TABURI.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={tab === t.id}
                onClick={() => setTab(t.id)}
                className={`inline-flex min-h-11 items-center px-4 text-sm ${
                  tab === t.id
                    ? 'pixel-frame-flat bg-accent text-void [--px-c:var(--color-accent-strong)]'
                    : 'bg-surface-2 text-ink-muted hover:text-ink'
                }`}
              >
                {t.titlu}
              </button>
            ))}
          </div>
          {pid !== null && (
            <div key={pid} className="space-y-8">
              {tab === 'structura' && <Structura pid={pid} />}
              {tab === 'plan' && <Plan pid={pid} voc={voc} />}
              {tab === 'pregatire' && <Pregatire pid={pid} voc={voc} />}
              {tab === 'disponibilitate' && <Disponibilitate pid={pid} voc={voc} />}
              {tab === 'cerinte' && <Cerinte pid={pid} voc={voc} />}
              {tab === 'rulari' && <Rulari pid={pid} voc={voc} onDeschide={deschideVarianta} />}
              {tab === 'variante' && (
                <Variante
                  pid={pid}
                  voc={voc}
                  deschisa={varianta}
                  onDeschide={setVarianta}
                  onRulare={() => setTab('rulari')}
                />
              )}
            </div>
          )}
        </>
      )}
    </AdminPage>
  )
}

/* Câmp numeric care salvează la ieșirea din câmp (sau Enter), doar dacă valoarea s-a schimbat. */
export function NumarInline({
  valoare,
  onSalveaza,
  min = 1,
  max = 2000,
  eticheta,
  gol = '-',
}: {
  valoare: number | null
  onSalveaza: (v: number | null) => void
  min?: number
  max?: number
  eticheta: string
  gol?: string
}) {
  const [text, setText] = useState(valoare?.toString() ?? '')
  useEffect(() => setText(valoare?.toString() ?? ''), [valoare])
  const salveaza = () => {
    const v = text.trim() === '' ? null : Number(text)
    if (v !== null && (!Number.isFinite(v) || v < min || v > max)) {
      setText(valoare?.toString() ?? '')
      return
    }
    if (v !== valoare) onSalveaza(v)
  }
  return (
    <input
      aria-label={eticheta}
      inputMode="numeric"
      placeholder={gol}
      className={`${INPUT} w-24`}
      value={text}
      onChange={(e) => setText(e.target.value.replace(/[^0-9]/g, ''))}
      onBlur={salveaza}
      onKeyDown={(e) => e.key === 'Enter' && (e.target as HTMLInputElement).blur()}
    />
  )
}
