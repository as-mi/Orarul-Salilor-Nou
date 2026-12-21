import { useApi } from '../api'
import { AdminPage, Mesaj, SeIncarca } from '../ui'
import { STARI_CAMPANIE, URL_ADMIN, type Campanii } from '../../tutoriate/api'

/* Tutoriatele ASMI (permisiunea `tutoriate`): campania semestrului, de la recrutare la sesiune. */
export function TutoriateAdminView() {
  const { data, eroare } = useApi<Campanii>(`${URL_ADMIN}/campanii`)

  return (
    <AdminPage
      titlu="Tutoriate"
      descriere="Campania de tutoriate a semestrului: pozițiile deschise, formularul de înscriere, selecția tutorilor, planificarea și publicarea."
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : data.campanii.length === 0 ? (
        <p className="text-sm text-ink-muted">Nicio campanie încă.</p>
      ) : (
        <ul className="space-y-2 text-sm">
          {data.campanii.map((c) => (
            <li key={c.id} className="text-ink">
              {c.an_univ}, semestrul {c.semestru} · <span className="text-ink-muted">{STARI_CAMPANIE[c.stare]}</span>
            </li>
          ))}
        </ul>
      )}
    </AdminPage>
  )
}
