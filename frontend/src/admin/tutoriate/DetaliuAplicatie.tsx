import { useApi } from '../api'
import { Mesaj, SeIncarca } from '../ui'
import { GrilaDisponibilitate } from '../../tutoriate/GrilaDisponibilitate'
import { STARI_DEROGARE, URL_ADMIN, type AplicatieDetaliu } from '../../tutoriate/api'

/* Detaliile unei aplicații: răspunsurile, materiile (cu derogările) și disponibilitatea. */

const ZILE = ['Luni', 'Marti', 'Miercuri', 'Joi', 'Vineri'] as const
const SLOTURI = [8, 10, 12, 14, 16, 18]

export function DetaliuAplicatie({ id }: { id: number; cid: number; onSchimbat: () => void }) {
  const { data: a, eroare } = useApi<AplicatieDetaliu>(`${URL_ADMIN}/aplicatii/${id}`)

  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!a) return <SeIncarca />

  return (
    <div className="space-y-4 bg-canvas p-3">
      <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[max-content_1fr]">
        <dt className="text-ink-muted">Email</dt>
        <dd className="break-all text-ink">{a.email ?? '—'}</dd>
        <dt className="text-ink-muted">Grupa</dt>
        <dd className="text-ink">
          {a.grupa ?? '—'}
          {a.an_studiu && `, anul ${a.an_studiu}`}
        </dd>
      </dl>
      {a.raspunsuri.length > 0 && (
        <div className="space-y-2">
          <h4 className="hud text-gold">Răspunsuri</h4>
          {a.raspunsuri.map((r) => (
            <div key={r.intrebare} className="text-sm">
              <div className="text-xs font-semibold text-ink-muted">{r.intrebare}</div>
              <div className="whitespace-pre-wrap text-ink">{Array.isArray(r.raspuns) ? r.raspuns.join(', ') : r.raspuns}</div>
            </div>
          ))}
        </div>
      )}
      <div className="space-y-2">
        <h4 className="hud text-gold">Materii</h4>
        <ul className="space-y-1.5 text-sm">
          {a.materii.map((m) => (
            <li key={m.id_pozitie} className="text-ink">
              {m.materie}{' '}
              <span className="text-xs text-ink-muted">
                · {m.eligibil ? 'eligibil' : m.fortat ? 'eligibil (forțat)' : 'neeligibil'}
                {m.stare_derogare && ` · ${STARI_DEROGARE[m.stare_derogare]}`}
                {m.alocat && ' · alocat'}
              </span>
              {m.justificare && <div className="whitespace-pre-wrap text-xs text-ink-muted">„{m.justificare}”</div>}
            </li>
          ))}
        </ul>
      </div>
      <div className="space-y-2">
        <h4 className="hud text-gold">Disponibilitate</h4>
        <GrilaDisponibilitate zile={[...ZILE]} sloturi={SLOTURI} valoare={a.disponibilitate} onChange={() => undefined} dezactivat />
      </div>
    </div>
  )
}
