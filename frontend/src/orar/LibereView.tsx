import { useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { dataRo } from '../admin/api'
import { Mesaj, Pagina, SeIncarca } from '../components/ui'
import { ZILE_AFISARE, type SaliLibere } from './api'

/* Sălile libere într-o fereastră de timp. */
export function LibereView({ params }: { params: URLSearchParams }) {
  const data_ = params.get('data') ?? ''
  const de = params.get('de') ?? ''
  const pana = params.get('pana') ?? ''
  const q = new URLSearchParams({ data: data_, de_la: de, pana_la: pana })
  const { data, eroare } = useApi<SaliLibere>(data_ && de && pana ? `/api/orar/sali-libere?${q}` : null)

  return (
    <Pagina
      eticheta={<a href={linkRuta('acasa', null, { tab: 'fereastra' })} className="hover:text-ink">← Săli disponibile</a>}
      titlu="Săli libere"
      descriere={data && `${ZILE_AFISARE[data.zi]}, ${dataRo(data.data)}, ${data.de_la}–${data.pana_la}`}
    >
      {!data_ && (
        <Mesaj ton="avertisment">
          Alege o dată și un interval în{' '}
          <a href={linkRuta('acasa', null, { tab: 'fereastra' })} className="underline decoration-dotted underline-offset-4">
            Săli disponibile
          </a>
          .
        </Mesaj>
      )}
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {data_ && !data && !eroare && <SeIncarca />}
      {data && (
        <>
          {data.nedidactica ? (
            <Mesaj ton="ok">
              Zi fără activitate didactică{data.perioada_zilei ? ` (${data.perioada_zilei})` : ''}: toate sălile sunt libere după orar.
            </Mesaj>
          ) : data.saptamana ? (
            <Mesaj ton="info">
              Săptămâna {data.saptamana.numar} ({data.saptamana.paritate === 'SI' ? 'impară' : 'pară'})
              {data.saptamana.exact ? '' : ', număr aproximativ'}. {data.ocupate} săli sunt ocupate în acest interval.
            </Mesaj>
          ) : (
            <Mesaj ton="avertisment">
              Săptămâna academică a acestei zile nu e cunoscută, așa că toate orele din două în două săptămâni sunt socotite
              ocupate. {data.ocupate} săli sunt ocupate.
            </Mesaj>
          )}
          {data.libere.length === 0 ? (
            <p className="text-sm text-ink-muted">Nicio sală liberă în acest interval.</p>
          ) : (
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {data.libere.map((s) => (
                <li key={s.slug}>
                  <a href={linkRuta('sala', s.slug)} className="pixel-frame-flat block bg-surface px-3 py-3 [--px-c:var(--color-grass)] hover:bg-surface-2">
                    <span className="block text-lg text-ink">{s.nume}</span>
                    <span className="text-xs text-ink-muted">{s.nr_locuri ? `${s.nr_locuri} locuri` : 'vezi orarul'}</span>
                  </a>
                </li>
              ))}
            </ul>
          )}
          <p className="text-xs text-ink-muted">
            După orarul {data.perioada.an}, semestrul {data.perioada.semestru}. Rezervările și evenimentele nu sunt incluse.
          </p>
        </>
      )}
    </Pagina>
  )
}
