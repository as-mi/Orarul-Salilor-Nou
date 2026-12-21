import { useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { Sectiune } from '../components/ui'
import { ZILE_AFISARE, type Activitate } from '../orar/api'

/* În „Orarul meu”, pentru un tutor fără grupă salvată: tutoriatele pe care le ține, din
   `/api/eu/orar` (care le întoarce și fără grupă). */

type Raspuns = { grupa: unknown; activitati?: Activitate[] }

export function TutoriateTinute() {
  const { data } = useApi<Raspuns>('/api/eu/orar')
  const lista = (data?.activitati ?? []).filter((a) => a.tinut)
  if (lista.length === 0) return null
  return (
    <Sectiune titlu="Tutoriatele pe care le ții">
      <ul className="space-y-1.5">
        {lista.map((a) => (
          <li key={a.id} className="flex flex-wrap items-baseline gap-x-3 bg-canvas px-3 py-2 text-sm">
            <span className="w-36 shrink-0 font-mono text-base text-ink-muted">
              {ZILE_AFISARE[a.zi] ?? a.zi} {a.inceput}–{a.sfarsit}
            </span>
            <span className="min-w-0 flex-1 font-semibold text-ink">{a.materie}</span>
            {a.exceptie_saptamana && <span className="text-gold">{a.exceptie_saptamana} săptămâna aceasta</span>}
            {a.sala && <span className="text-ink-muted">{a.sala}</span>}
          </li>
        ))}
      </ul>
      <a href={linkRuta('tutoriate', 'mele')} className="hud mt-3 inline-block text-accent hover:text-gold">
        Tutoriatele mele →
      </a>
    </Sectiune>
  )
}
