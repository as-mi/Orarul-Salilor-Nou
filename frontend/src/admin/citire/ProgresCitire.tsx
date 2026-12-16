import { useEffect, useRef, useState } from 'react'
import { CheckIcon } from '../../components/icons'
import { useApi, type CitireWeb } from '../api'
import { Buton, Mesaj, SeIncarca, Sectiune } from '../ui'

/* „3 min 12 s”, „1 h 4 min” */
export function durataRo(s: number): string {
  if (s < 60) return `${s} s`
  if (s < 3600) return `${Math.floor(s / 60)} min ${s % 60} s`
  return `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min`
}

/* Secundele venite de la server, numărate mai departe în browser între două cereri. Baza se
   pune din nou la fiecare răspuns (`sursa` e obiectul nou primit), nu doar când valoarea se
   schimbă: două răspunsuri la rând cu „ultimul pas acum 1 s” înseamnă 1 s, nu 1 s + 2 s. */
function useCeas(secunde: number | null, sursa: object): number | null {
  const [, setTic] = useState(0)
  const baza = useRef({ sursa, la: Date.now() })
  if (baza.current.sursa !== sursa) baza.current = { sursa, la: Date.now() }
  useEffect(() => {
    if (secunde === null) return
    const t = setInterval(() => setTic((x) => x + 1), 1000)
    return () => clearInterval(t)
  }, [secunde])
  return secunde === null ? null : secunde + Math.floor((Date.now() - baza.current.la) / 1000)
}

const VIZIBILE = 14

/* Ce face acum o citire care așteaptă sau rulează: etapele bifate, bara etapei curente,
   ceasul și ultimele linii din jurnal, ca să se vadă că lucrează. */
export function ProgresCitire({ citire }: { citire: CitireWeb }) {
  const durata = useCeas(citire.durata_s, citire)
  const tacere = useCeas(citire.ultimul_pas_s, citire)
  const [tot, setTot] = useState(false)

  if (citire.stare === 'asteapta') {
    return (
      <Sectiune titlu={`Citirea #${citire.id}`}>
        <Mesaj ton="info">
          Așteaptă serviciul cititor{durata !== null && ` de ${durataRo(durata)}`}. Pornește singură imediat ce serviciul
          e liber; pagina se actualizează singură.
        </Mesaj>
      </Sectiune>
    )
  }

  const etapa = citire.etapa ?? 0
  const procent = citire.total ? Math.round(((citire.pas ?? 0) / citire.total) * 100) : null
  const linii = tot ? citire.jurnal : citire.jurnal.slice(-VIZIBILE)

  return (
    <Sectiune titlu={`Citirea #${citire.id} · rulează`}>
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1 text-sm text-ink-muted">
        {durata !== null && (
          <span>
            rulează de <span className="font-mono text-ink">{durataRo(durata)}</span>
          </span>
        )}
        {tacere !== null && (
          <span className={tacere > 90 ? 'text-gold' : ''}>
            ultimul pas: acum <span className="font-mono">{durataRo(tacere)}</span>
            {tacere > 90 && ' (o pagină grea sau Drive lent; continuă să aștepte)'}
          </span>
        )}
        {citire.creat_de && <span>pornită de {citire.creat_de}</span>}
      </div>

      <ol className="mt-4 space-y-2" aria-label="Etapele citirii">
        {citire.etape.map((nume, i) => {
          const nr = i + 1
          const stare = nr < etapa ? 'gata' : nr === etapa ? 'acum' : 'urmeaza'
          return (
            <li key={nr} className={`flex items-center gap-3 text-sm ${stare === 'urmeaza' ? 'text-ink-muted opacity-60' : 'text-ink'}`}>
              <span
                className={`flex h-6 w-6 shrink-0 items-center justify-center font-mono text-xs ${
                  stare === 'gata' ? 'bg-grass text-void' : stare === 'acum' ? 'bg-accent text-void pixel-bob' : 'bg-surface-2'
                }`}
                aria-hidden
              >
                {stare === 'gata' ? <CheckIcon className="h-3 w-3" /> : nr}
              </span>
              <span className={stare === 'acum' ? 'font-semibold' : ''}>
                {nume}
                <span className="sr-only">{stare === 'gata' ? ' (gata)' : stare === 'acum' ? ' (acum)' : ' (urmează)'}</span>
              </span>
              {stare === 'acum' && citire.total !== null && (
                <span className="ml-auto font-mono text-xs text-ink-muted">
                  {citire.pas ?? 0} / {citire.total} pagini
                </span>
              )}
            </li>
          )
        })}
      </ol>

      {procent !== null && (
        <div
          className="mt-3 h-3 bg-surface-2"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={procent}
          aria-label={`Etapa ${etapa}: ${procent}%`}
        >
          <div className="h-full bg-accent transition-[width] duration-500" style={{ width: `${procent}%` }} />
        </div>
      )}

      {citire.progres && (
        <p className="mt-3 text-sm text-ink" aria-live="polite">
          <span className="cursor-blink text-accent">▌</span> {citire.progres}
        </p>
      )}

      {citire.jurnal.length > 0 && <Jurnal linii={linii} total={citire.jurnal.length} tot={tot} onTot={setTot} />}
    </Sectiune>
  )
}

function Jurnal({ linii, total, tot, onTot }: { linii: string[]; total: number; tot: boolean; onTot: (v: boolean) => void }) {
  const cutie = useRef<HTMLDivElement>(null)
  // pornește jos, la cele mai noi linii, și rămâne acolo cât timp adminul nu derulează în sus
  const jos = useRef(true)
  useEffect(() => {
    if (jos.current && cutie.current) cutie.current.scrollTop = cutie.current.scrollHeight
  }, [linii])
  const laDerulare = () => {
    const el = cutie.current
    if (el) jos.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40
  }
  return (
    <div className="mt-4">
      <div className="mb-2 flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-ink-muted">Jurnal</h3>
        {total > VIZIBILE && (
          <button type="button" onClick={() => onTot(!tot)} className="text-xs text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
            {tot ? `doar ultimele ${VIZIBILE}` : `tot jurnalul (${total} linii)`}
          </button>
        )}
      </div>
      <div ref={cutie} onScroll={laDerulare} className="max-h-80 overflow-y-auto bg-canvas px-3 py-2 font-mono text-xs leading-relaxed">
        {linii.map((l, i) => {
          const atentie = /atenție|eroare/.test(l)
          return (
            <div key={i} className={atentie ? 'text-gold' : 'text-ink-muted'}>
              <span className="opacity-60">{l.slice(0, 8)}</span>
              <span className={atentie ? '' : 'text-ink'}>{l.slice(8)}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}

/* Jurnalul unei citiri terminate, cerut doar când adminul îl deschide. */
export function JurnalCitire({ id, durata }: { id: number; durata: number | null }) {
  const [deschis, setDeschis] = useState(false)
  const [tot, setTot] = useState(true)
  const detaliu = useApi<CitireWeb>(deschis ? `/api/admin/citire-web/${id}` : null)
  return (
    <div className="mt-4">
      <Buton onClick={() => setDeschis(!deschis)} aria-expanded={deschis}>
        {deschis ? 'Ascunde jurnalul' : 'Jurnalul citirii'}
        {durata !== null && ` · a durat ${durataRo(durata)}`}
      </Buton>
      {deschis &&
        (!detaliu.data ? (
          <SeIncarca />
        ) : detaliu.data.jurnal.length === 0 ? (
          <p className="mt-2 text-sm text-ink-muted">Citirea nu are jurnal (e mai veche decât jurnalul).</p>
        ) : (
          <Jurnal linii={detaliu.data.jurnal} total={detaliu.data.jurnal.length} tot={tot} onTot={setTot} />
        ))}
    </div>
  )
}
