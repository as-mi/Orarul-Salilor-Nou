import { dataOraRo, useApi, type Overview } from '../admin/api'
import { MesajTermen } from '../admin/structura/StructuraView'
import { AdminPage, Buton, Cifra, Mesaj, SeIncarca, Sectiune } from '../admin/ui'
import type { AdminView } from './AdminPanel'

/* Starea datelor dintr-o privire, cu drumul spre acțiunea potrivită. */
export function AdminOverview({ onNavigate, vizibile }: { onNavigate: (v: AdminView) => void; vizibile: AdminView[] }) {
  const { data, eroare } = useApi<Overview>('/api/admin/overview')
  // butonul spre o secțiune apare doar dacă secțiunea e permisă contului
  const spre = (v: AdminView, text: string) => (vizibile.includes(v) ? <Buton onClick={() => onNavigate(v)}>{text}</Buton> : undefined)

  return (
    <AdminPage titlu="Overview" descriere="Ce orar vede site-ul, când a fost încărcat ultima dată și dacă anul universitar e configurat.">
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : (
        <>
          {data.termene.map((t) => (
            <MesajTermen key={t.an} t={t} />
          ))}

          {vizibile.includes('sesizari') && data.numere.sesizari_noi > 0 && (
            <Mesaj ton="avertisment">
              <span className="flex flex-wrap items-center justify-between gap-3">
                {data.numere.sesizari_noi === 1 ? 'O sesizare nouă' : `${data.numere.sesizari_noi} sesizări noi`} de la vizitatori.
                {spre('sesizari', 'Vezi sesizările')}
              </span>
            </Mesaj>
          )}

          <div className="grid gap-6 md:grid-cols-2">
            <Sectiune
              titlu="Orarul afișat"
              actiuni={spre('incarcare', 'Încarcă un orar')}
            >
              {data.perioada ? (
                <>
                  <p className="font-mono text-3xl leading-none text-ink">
                    {data.perioada.an} · sem. {data.perioada.semestru}
                  </p>
                  <p className="mt-2 text-sm text-ink-muted">
                    {data.perioada.implicita ? 'aleasă ca implicită' : 'cea mai recentă cu ore (nicio perioadă implicită)'}
                  </p>
                </>
              ) : (
                <p className="text-sm text-ink-muted">Niciun orar încărcat încă.</p>
              )}
              {data.ultimul_import && (
                <p className="mt-4 break-words text-sm text-ink-muted">
                  Ultimul import: {data.ultimul_import.an} · sem. {data.ultimul_import.semestru}
                  {data.ultimul_import.ingestat_la && `, ${dataOraRo(data.ultimul_import.ingestat_la)}`}
                  <br />
                  <span className="font-mono text-base">{data.ultimul_import.sursa}</span>
                </p>
              )}
            </Sectiune>

            <Sectiune
              titlu="Structura anului"
              actiuni={spre('structura', 'Editează')}
            >
              <ul className="space-y-2 text-sm">
                {data.termene.map((t) => (
                  <li key={t.an} className="flex items-center justify-between gap-3">
                    <span className="font-mono text-lg text-ink">{t.an}</span>
                    <span className={t.stare === 'ok' ? 'text-grass' : t.stare === 'intarziat' ? 'text-coral' : 'text-gold'}>
                      {t.stare === 'ok' ? 'completă' : t.stare === 'intarziat' ? 'termen depășit' : `${t.zile_ramase} zile rămase`}
                    </span>
                  </li>
                ))}
              </ul>
            </Sectiune>
          </div>

          <Sectiune titlu="În baza de date" actiuni={spre('schema', 'Vezi schema')}>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
              <Cifra eticheta="ore" valoare={data.numere.ore} />
              <Cifra eticheta="formațiuni" valoare={data.numere.grupe} />
              <Cifra eticheta="săli" valoare={data.numere.sali} />
              <Cifra eticheta="profesori" valoare={data.numere.profesori} />
              <Cifra eticheta="materii" valoare={data.numere.materii} />
            </div>
          </Sectiune>
        </>
      )}
    </AdminPage>
  )
}
