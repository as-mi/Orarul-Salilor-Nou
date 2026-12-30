import { useEffect, useState } from 'react'
import { useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { URL_PUBLIC, type TutoriatePublice } from './api'
import { ramas, termenRo } from './termen'

/* Pe prima pagină, cât recrutarea tutorilor e deschisă: anunțul vizibil și, dacă e stabilit
   un termen-limită, numărătoarea inversă până la el (#45). */

function Numaratoare({ termen }: { termen: string }) {
  const [acum, setAcum] = useState(() => Date.now())
  useEffect(() => {
    const t = window.setInterval(() => setAcum(Date.now()), 1000)
    return () => window.clearInterval(t)
  }, [])
  const r = ramas(termen, acum)
  if (!r) return <p className="mt-3 text-sm text-ink-muted">Termenul-limită a trecut.</p>
  const celule: [number, string][] = [[r.zile, r.zile === 1 ? 'zi' : 'zile'], [r.ore, 'ore'], [r.minute, 'minute'], [r.secunde, 'secunde']]
  return (
    <>
      <div className="mt-4 grid grid-cols-4 gap-2 sm:max-w-md" aria-hidden="true">
        {celule.map(([n, et]) => (
          <div key={et} className="bg-canvas px-2 py-3 text-center">
            <div className="font-mono text-3xl leading-none text-gold">{String(n).padStart(2, '0')}</div>
            <div className="mt-1 text-xs text-ink-muted">{et}</div>
          </div>
        ))}
      </div>
      <p className="sr-only">
        Mai sunt {r.zile} zile și {r.ore} ore până la termen.
      </p>
    </>
  )
}

export function RecrutareTutori() {
  const { data } = useApi<TutoriatePublice>(`${URL_PUBLIC}/campanie`)
  if (!data?.recrutare_deschisa) return null
  return (
    <section className="pixel-frame mt-8 bg-surface p-5" aria-labelledby="recrutare-tutori">
      <h2 id="recrutare-tutori" className="pixel-title text-2xl text-gold">
        ASMI caută tutori
      </h2>
      <p className="mt-2 text-sm text-ink-muted">
        Ține un tutoriat săptămânal pentru studenții din anii mai mici.
        {data.termen_aplicare && <> Aplicațiile se închid pe {termenRo(data.termen_aplicare)}.</>}
      </p>
      {data.termen_aplicare && <Numaratoare termen={data.termen_aplicare} />}
      <a href={linkRuta('tutoriate', 'aplica')} className="hud mt-4 inline-block text-accent hover:text-gold">
        Aplică acum →
      </a>
    </section>
  )
}
