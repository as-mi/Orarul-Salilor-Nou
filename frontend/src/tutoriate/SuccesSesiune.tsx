import { useApi } from '../lib/http'
import { URL_PUBLIC, type TutoriatePublice } from './api'

/* Pe prima pagină, după ce campania trece în „sesiune încheiată”: urarea și tutoriatele
   semestrului, fiecare cu repository-ul de materiale (cele fără link rămân listate). */

const link = 'text-accent underline decoration-dotted underline-offset-4 hover:text-gold'

export function SuccesSesiune() {
  const { data } = useApi<TutoriatePublice>(`${URL_PUBLIC}/campanie`)
  if (data?.campanie?.stare !== 'sesiune_incheiata') return null
  const materii = [...new Map(data.tutoriate.map((t) => [`${t.materie}|${t.link_github ?? ''}`, t])).values()]
  return (
    <section className="pixel-frame mt-8 bg-surface p-5" aria-labelledby="succes-sesiune">
      <h2 id="succes-sesiune" className="pixel-title text-2xl text-gold">
        Mult succes în sesiune!
      </h2>
      <p className="mt-2 text-sm text-ink-muted">Materialele tutoriatelor ASMI din semestrul acesta, ca să le ai la îndemână.</p>
      {materii.length > 0 && (
        <ul className="mt-4 grid gap-2 sm:grid-cols-2">
          {materii.map((t) => (
            <li key={t.id} className="flex flex-wrap items-baseline justify-between gap-x-3 bg-canvas px-3 py-2 text-sm">
              <span className="font-semibold text-ink">
                {t.materie} <span className="font-normal text-ink-muted">· {t.specializare} {t.serii.join(', ')}</span>
              </span>
              {t.link_github ? (
                <a href={t.link_github} target="_blank" rel="noopener noreferrer" className={link}>
                  materiale<span className="sr-only"> pentru {t.materie} pe GitHub (se deschide într-o filă nouă)</span>
                </a>
              ) : (
                <span className="text-ink-muted">fără materiale publicate</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
