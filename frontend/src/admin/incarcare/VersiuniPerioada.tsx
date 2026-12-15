import { useState } from 'react'
import { api, dataOraRo, useApi } from '../api'
import { Buton, Insigna, Mesaj, SeIncarca } from '../ui'

type Versiune = {
  id: number
  numar: number
  fel: 'csv' | 'web'
  sursa: string
  amprenta: string
  nr_ore: number
  restaurata_din: number | null
  creata_de: string | null
  creata_la: string
  in_vigoare: boolean
}
type Versiuni = { an: string; semestru: number; ore_acum: number; versiuni: Versiune[] }

type RandDif = { formatiune: string; zi: string; ore: string; materie: string; tip: string; profesor: string; sala: string; frecventa: string; semigrupa: string }
type Diferente = { versiune: number; fata_de: number; in_plus: RandDif[]; in_minus: RandDif[]; total_plus: number; total_minus: number }

/* Versiunile orarului unui semestru: fiecare import aplicat (fișier sau citire de pe site),
   de la cel mai nou. Una veche se poate descărca, compara cu cea în vigoare sau restaura. */
export function VersiuniPerioada({ id, onSchimbat }: { id: number; onSchimbat: () => void }) {
  const { data, eroare } = useApi<Versiuni>(`/api/admin/perioade/${id}/versiuni`)
  const [comparata, setComparata] = useState<number | null>(null)
  const [lucreaza, setLucreaza] = useState<number | null>(null)
  const [eroareAct, setEroareAct] = useState<string | null>(null)

  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!data) return <SeIncarca />

  const restaureaza = async (v: Versiune) => {
    const intrebare = `Restaurezi versiunea ${v.numar} (${v.nr_ore} ore)? Orarul în vigoare pentru ${data.an}, sem. ${data.semestru} va fi înlocuit, dar rămâne în istoric.`
    if (!window.confirm(intrebare)) return
    setLucreaza(v.id)
    setEroareAct(null)
    try {
      await api.post(`/api/admin/versiuni/${v.id}/restaureaza`)
      onSchimbat()
    } catch (e) {
      setEroareAct((e as Error).message)
      setLucreaza(null)
    }
  }

  return (
    <div className="space-y-2">
      {eroareAct && <Mesaj ton="eroare">{eroareAct}</Mesaj>}
      {data.versiuni.length === 0 ? (
        <p className="text-sm text-ink-muted">
          Nicio versiune păstrată: importurile făcute înainte de versionare nu au fost salvate. Următorul import pentru acest semestru
          devine versiunea 1.
        </p>
      ) : (
        <ol className="space-y-1.5">
          {data.versiuni.map((v) => (
            <li key={v.id} className={`border-l-[3px] bg-surface px-3 py-2 ${v.in_vigoare ? 'border-grass' : 'border-line'}`}>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
                <span className="font-display text-xl leading-none text-ink">v{v.numar}</span>
                {v.in_vigoare && <Insigna ton="ok">în vigoare</Insigna>}
                {v.restaurata_din && <Insigna>restaurată din v{v.restaurata_din}</Insigna>}
                <span className="text-sm text-ink">{dataOraRo(v.creata_la)}</span>
                <span className="text-sm text-ink-muted">
                  {v.fel === 'web' ? 'citire de pe site' : 'fișier'} · {v.nr_ore} ore{v.creata_de ? ` · ${v.creata_de}` : ''}
                </span>
                <span className="flex flex-wrap gap-2 sm:ml-auto">
                  <a
                    href={`/api/admin/versiuni/${v.id}/fisier`}
                    download
                    className="pixel-frame pixel-press inline-flex min-h-9 items-center bg-surface-2 px-3 text-sm text-ink hover:text-accent"
                  >
                    Descarcă CSV
                  </a>
                  {!v.in_vigoare && (
                    <>
                      <Buton onClick={() => setComparata(comparata === v.id ? null : v.id)} aria-expanded={comparata === v.id}>
                        {comparata === v.id ? 'Ascunde diferențele' : 'Compară'}
                      </Buton>
                      <Buton varianta="pericol" onClick={() => void restaureaza(v)} disabled={lucreaza !== null}>
                        {lucreaza === v.id ? 'Se restaurează…' : 'Restaurează'}
                      </Buton>
                    </>
                  )}
                </span>
              </div>
              <div className="mt-1 break-all font-mono text-xs text-ink-muted">
                {v.sursa} · sha256:{v.amprenta}
              </div>
              {comparata === v.id && <Comparatie id={v.id} />}
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}

function Comparatie({ id }: { id: number }) {
  const { data, eroare } = useApi<Diferente>(`/api/admin/versiuni/${id}/diferente`)
  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!data) return <SeIncarca />
  if (data.total_plus === 0 && data.total_minus === 0)
    return <p className="mt-2 text-sm text-ink-muted">Aceleași activități ca v{data.fata_de} (în vigoare).</p>
  return (
    <div className="mt-3 grid gap-3 lg:grid-cols-2">
      <ListaDif
        titlu={`${data.total_plus} doar în v${data.versiune}`}
        nota="s-ar adăuga la restaurare"
        randuri={data.in_plus}
        total={data.total_plus}
        plus
      />
      <ListaDif
        titlu={`${data.total_minus} doar în v${data.fata_de} (în vigoare)`}
        nota="s-ar pierde la restaurare"
        randuri={data.in_minus}
        total={data.total_minus}
      />
    </div>
  )
}

function ListaDif({ titlu, nota, randuri, total, plus }: { titlu: string; nota: string; randuri: RandDif[]; total: number; plus?: boolean }) {
  const text = plus ? 'text-grass' : 'text-coral'
  return (
    <div className="min-w-0">
      <div className="mb-1.5 text-xs text-ink-muted">
        <span className={text}>{titlu}</span> · {nota}
      </div>
      {randuri.length === 0 ? (
        <p className="text-sm text-ink-muted">nimic</p>
      ) : (
        <ul className="max-h-72 space-y-1 overflow-y-auto">
          {randuri.map((r, i) => (
            <li key={i} className={`border-l-[3px] bg-canvas px-2.5 py-1.5 text-sm ${plus ? 'border-grass' : 'border-coral'}`}>
              <span className={`mr-1.5 font-mono ${text}`}>{plus ? '+' : '−'}</span>
              <span className="text-ink">
                {r.zi} {r.ore} · {r.materie}
                {r.tip && ` (${r.tip})`}
              </span>
              <span className="block text-xs text-ink-muted">
                {[r.formatiune, r.semigrupa, r.profesor, r.sala, r.frecventa].filter(Boolean).join(' · ')}
              </span>
            </li>
          ))}
          {total > randuri.length && <li className="text-xs text-ink-muted">… și încă {total - randuri.length}</li>}
        </ul>
      )}
    </div>
  )
}
