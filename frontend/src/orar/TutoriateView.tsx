import { useMemo, useState } from 'react'
import { api, useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { INPUT, Mesaj, Pagina, SeIncarca } from '../components/ui'
import { CardTutoriat } from '../tutoriate/CardTutoriat'
import { URL_PUBLIC, type TutoriatPublic, type TutoriatePublice } from '../tutoriate/api'
import { termenRo } from '../tutoriate/termen'

/* Tutoriatele semestrului: ale campaniei ASMI active (cu tutori, linkuri, anunțuri și excepții)
   sau, fără campanie, cele citite de pe site-ul FMI. Filtre: specializare, an, serie, „doar ale
   mele” (seria grupei din „Orarul meu”). Pe orarul grupei apar la „Afișează: Tutoriate”. */

const fara = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const unice = <T,>(xs: T[]) => [...new Set(xs)].sort()

export function TutoriateView({ tutor = false }: { tutor?: boolean }) {
  const { data, setData, eroare } = useApi<TutoriatePublice>(`${URL_PUBLIC}/campanie`)
  const [eroareAlegere, setEroareAlegere] = useState<string | null>(null)
  const [filtru, setFiltru] = useState('')
  const [spec, setSpec] = useState('')
  const [an, setAn] = useState('')
  const [serie, setSerie] = useState('')
  const [aleMele, setAleMele] = useState(false)
  const mea = data?.serie_mea ?? null

  const alMeu = (t: TutoriatPublic) => !!mea && t.specializare === mea.specializare && t.serii.includes(mea.serie)
  // se poate bifa în „Orarul meu” doar ce apare pe orarul grupei: aceeași specializare și an
  const deAles = (t: TutoriatPublic) => !!mea && t.specializare === mea.specializare && t.an_studiu === mea.an_studiu

  const alege = async (t: TutoriatPublic, ales: boolean) => {
    try {
      const r = await api.put<{ tutoriate_alese: string[] }>('/api/eu/orar/tutoriate', { cheie: t.cheie, ales })
      if (data) setData({ ...data, alese: r.tutoriate_alese })
      setEroareAlegere(null)
    } catch (e) {
      setEroareAlegere((e as Error).message)
    }
  }

  const grupe = useMemo(() => {
    const q = fara(filtru.trim())
    const m = new Map<string, TutoriatPublic[]>()
    for (const t of data?.tutoriate ?? []) {
      if (q && !fara(`${t.materie} ${t.serii.join(' ')} ${t.sala ?? ''} ${t.tutori.join(' ')}`).includes(q)) continue
      if (spec && t.specializare !== spec) continue
      if (an && String(t.an_studiu) !== an) continue
      if (serie && !t.serii.includes(serie)) continue
      if (aleMele && !alMeu(t)) continue
      const titlu = `${t.specializare} · ${t.serii.length === 1 ? `seria ${t.serii[0]}` : `seriile ${t.serii.join(', ')}`}`
      m.set(titlu, [...(m.get(titlu) ?? []), t])
    }
    return [...m.entries()]
  }, [data, filtru, spec, an, serie, aleMele, mea])

  const toate = data?.tutoriate ?? []
  const specs = unice(toate.map((t) => t.specializare))
  const ani = unice(toate.map((t) => t.an_studiu).filter((x): x is number => x !== null))
  const serii = unice(toate.flatMap((t) => t.serii))

  return (
    <Pagina
      lat
      eticheta={<a href={linkRuta('acasa')} className="hover:text-ink">← Prima pagină</a>}
      titlu="Tutoriate"
      descriere={
        data?.campanie
          ? `Tutoriatele ASMI, ${data.campanie.an_univ}, semestrul ${data.campanie.semestru}. Le poți afișa și pe orarul grupei tale, din „Afișează: Tutoriate”.`
          : 'Ședințele de tutoriat ale fiecărei serii, săptămânal. Le poți afișa și pe orarul grupei tale, din „Afișează: Tutoriate”.'
      }
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {tutor && (
        <a href={linkRuta('tutoriate', 'mele')} className="hud inline-block text-accent hover:text-gold">
          Tutoriatele mele →
        </a>
      )}
      {data?.recrutare_deschisa && (
        <Mesaj ton="info">
          ASMI caută tutori{data.termen_aplicare ? `, până pe ${termenRo(data.termen_aplicare)}` : ''}.{' '}
          <a href={linkRuta('tutoriate', 'aplica')} className="text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
            Aplică aici
          </a>
        </Mesaj>
      )}
      {!data ? (
        <SeIncarca />
      ) : toate.length === 0 ? (
        <p className="text-sm text-ink-muted">Niciun tutoriat publicat în acest semestru.</p>
      ) : (
        <>
          <div className="flex flex-wrap items-end gap-3">
            <label className="block w-full sm:max-w-xs">
              <span className="sr-only">Caută un tutoriat</span>
              <input className={INPUT} placeholder="caută materie, serie, sală sau tutor…" value={filtru} onChange={(e) => setFiltru(e.target.value)} />
            </label>
            <Selector eticheta="Specializarea" valoare={spec} optiuni={specs} onChange={setSpec} />
            <Selector eticheta="Anul" valoare={an} optiuni={ani.map(String)} onChange={setAn} />
            <Selector eticheta="Seria" valoare={serie} optiuni={serii} onChange={setSerie} />
            {mea && (
              <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
                <input type="checkbox" className="h-4 w-4 accent-[var(--color-accent)]" checked={aleMele} onChange={(e) => setAleMele(e.target.checked)} />
                Doar ale seriei mele ({mea.serie})
              </label>
            )}
          </div>
          {eroareAlegere && <Mesaj ton="eroare">{eroareAlegere}</Mesaj>}
          {grupe.length === 0 ? (
            <p className="text-sm text-ink-muted">Nimic nu se potrivește filtrelor.</p>
          ) : (
            <div className="grid gap-5 md:grid-cols-2">
              {grupe.map(([titlu, lista]) => (
                <section key={titlu} className="pixel-frame bg-surface p-4">
                  <h2 className="hud mb-3 text-gold">{titlu}</h2>
                  <ul className="space-y-2">
                    {lista.map((t) => (
                      <CardTutoriat
                        key={t.id}
                        t={t}
                        alAmeu={alMeu(t)}
                        ales={data.alese.includes(t.cheie)}
                        onAlege={deAles(t) ? (ales) => void alege(t, ales) : undefined}
                      />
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

function Selector({ eticheta, valoare, optiuni, onChange }: { eticheta: string; valoare: string; optiuni: string[]; onChange: (v: string) => void }) {
  if (optiuni.length < 2) return null
  return (
    <label className="block w-full min-[400px]:w-36">
      <span className="sr-only">{eticheta}</span>
      <select className={INPUT} value={valoare} onChange={(e) => onChange(e.target.value)} aria-label={eticheta}>
        <option value="">{eticheta}: toate</option>
        {optiuni.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    </label>
  )
}
