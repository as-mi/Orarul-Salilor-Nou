import { useMemo, useState } from 'react'
import { useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { INPUT, Mesaj, Pagina, SeIncarca } from '../components/ui'
import { ZILE_AFISARE, type Activitate, type PerioadaPublica } from './api'

/* Tutoriatele semestrului, pe serii: zi, oră, materie, sală (cu linkul la orarul sălii).
   Pe orarul grupei apar și ele, la „Afișează: Tutoriate” (ascunse până le bifezi). */

type Raspuns = { perioada: PerioadaPublica | null; domenii: Record<string, string>; tutoriate: Activitate[] }

const fara = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

export function TutoriateView() {
  const { data, eroare } = useApi<Raspuns>('/api/orar/tutoriate')
  const [filtru, setFiltru] = useState('')

  const serii = useMemo(() => {
    const q = fara(filtru.trim())
    const m = new Map<string, Activitate[]>()
    for (const t of data?.tutoriate ?? []) {
      if (q && !fara(`${t.pentru} ${t.materie} ${t.sala ?? ''}`).includes(q)) continue
      m.set(t.pentru, [...(m.get(t.pentru) ?? []), t])
    }
    return [...m.entries()]
  }, [data, filtru])

  return (
    <Pagina
      lat
      eticheta={<a href={linkRuta('acasa')} className="hover:text-ink">← Prima pagină</a>}
      titlu="Tutoriate"
      descriere={
        data?.perioada &&
        `Ședințele de tutoriat ale fiecărei serii, săptămânal. ${data.perioada.an}, semestrul ${data.perioada.semestru}. Le poți afișa și pe orarul grupei tale, din „Afișează: Tutoriate”.`
      }
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : data.tutoriate.length === 0 ? (
        <p className="text-sm text-ink-muted">Niciun tutoriat publicat în acest semestru.</p>
      ) : (
        <>
          <label className="block w-full max-w-sm">
            <span className="sr-only">Caută un tutoriat</span>
            <input className={INPUT} placeholder="caută materie, serie sau sală…" value={filtru} onChange={(e) => setFiltru(e.target.value)} />
          </label>
          {serii.length === 0 ? (
            <p className="text-sm text-ink-muted">Nimic nu se potrivește căutării.</p>
          ) : (
            <div className="grid gap-5 md:grid-cols-2">
              {serii.map(([serie, lista]) => (
                <section key={serie} className="pixel-frame bg-surface p-4">
                  <h2 className="hud mb-3 text-gold">{serie}</h2>
                  <ul className="space-y-2">
                    {lista.map((t) => (
                      <li key={t.id} className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5 text-sm">
                        <span className="w-28 shrink-0 font-mono text-base text-ink-muted">
                          {ZILE_AFISARE[t.zi] ?? t.zi} {t.inceput}
                        </span>
                        <span className="min-w-0 flex-1 font-semibold text-ink">{t.materie}</span>
                        {t.sala &&
                          (t.sala_slug ? (
                            <a href={linkRuta('sala', t.sala_slug)} className="text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
                              {t.sala}
                            </a>
                          ) : (
                            <span className="text-ink-muted">{t.sala}</span>
                          ))}
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          )}
        </>
      )}
    </Pagina>
  )
}
