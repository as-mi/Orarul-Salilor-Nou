import { useEffect, useState, type ReactNode } from 'react'
import type { UserInfo } from '../lib/api'
import { api, useApi } from '../lib/http'
import { Buton, Mesaj, Pagina, SeIncarca } from '../components/ui'
import { AlegeDepartament, InsignaDepartament } from '../components/Departament'
import { useDepartamente } from '../lib/departamente'
import type { Optiuni, RaspunsGrupaMea } from './api'
import { CampuriGrupa, Formular, Select, useAlegereGrupa } from './Cautare'
import { OrarView } from './OrarView'

/* „Orarul meu”: orarul grupei salvate pe cont. Grupa rămâne aceeași până o schimbă
   utilizatorul; la un an universitar nou, propunem grupa din anul următor (144 → 244),
   iar el o confirmă sau alege alta. Doar pentru cei conectați. */
export function OrarulMeuView({ user, loading }: { user: UserInfo | null; loading: boolean }) {
  const { data, setData, eroare } = useApi<RaspunsGrupaMea>(user ? '/api/eu/grupa' : null)
  const [alege, setAlege] = useState(false)
  const [eroareSalvare, setEroareSalvare] = useState<string | null>(null)
  const departamente = useDepartamente()
  const [departament, setDepartament] = useState<number | null>(user?.departament ?? null)
  const [salveazaDep, setSalveazaDep] = useState(false)
  useEffect(() => setDepartament(user?.departament ?? null), [user?.departament])
  const alegeDepartament = (id: number | null) => {
    setSalveazaDep(true)
    api
      .put<{ departament: number | null }>('/api/eu/departament', { id_departament: id })
      .then((r) => {
        setDepartament(r.departament)
        setEroareSalvare(null)
      })
      .catch((e: Error) => setEroareSalvare(e.message))
      .finally(() => setSalveazaDep(false))
  }

  const salveaza = (slug: string | null, semigrupa: string | null) =>
    api
      .put<RaspunsGrupaMea>('/api/eu/grupa', { slug, semigrupa })
      .then((r) => {
        setData(r)
        setAlege(false)
        setEroareSalvare(null)
      })
      .catch((e: Error) => setEroareSalvare(e.message))

  if (loading)
    return (
      <Cadru>
        <SeIncarca />
      </Cadru>
    )

  if (!user)
    return (
      <Cadru descriere="Conectează-te ca să-ți salvezi grupa: o alegi o dată, iar orarul ei te așteaptă aici de fiecare dată.">
        <a
          href="/auth/login"
          className="hud pixel-frame pixel-press inline-flex bg-accent px-4 py-3 text-void [--px-c:var(--color-accent-strong)] hover:bg-gold hover:[--px-c:var(--color-ink)]"
        >
          Conectează-te · Cont ASMI
        </a>
      </Cadru>
    )

  if (eroare)
    return (
      <Cadru>
        <Mesaj ton="eroare">{eroare}</Mesaj>
      </Cadru>
    )
  if (!data)
    return (
      <Cadru>
        <SeIncarca />
      </Cadru>
    )

  const eroareJos = eroareSalvare && <Mesaj ton="eroare">{eroareSalvare}</Mesaj>

  // an universitar nou: grupa salvată e din anul trecut
  if (data.grupa && data.invechita && !alege) {
    const p = data.propunere
    return (
      <Cadru
        titlu="Un an nou"
        descriere={`Orarul pentru ${data.an_curent} e publicat. Grupa ta salvată (${data.grupa.nume}) e din ${data.grupa.an_universitar}.`}
      >
        <section className="pixel-frame space-y-4 bg-surface p-4 [--px-c:var(--color-gold)] md:p-5">
          {p ? (
            <p className="text-base text-ink">
              Ai trecut în anul {(data.grupa.an_studiu ?? 0) + 1}? Grupa ta pare să fie <strong className="text-gold">{p.nume}</strong>
              {p.semigrupa && <> · {p.semigrupa.replace('_', ' ')}</>}.
            </p>
          ) : (
            <p className="text-base text-ink">Nu putem ghici grupa ta din anul acesta. Alege-o din listă.</p>
          )}
          <div className="flex flex-col gap-3 sm:flex-row">
            {p && (
              <Buton varianta="primar" onClick={() => salveaza(p.slug, p.semigrupa)}>
                Confirmă {p.nume}
              </Buton>
            )}
            <Buton varianta={p ? 'secundar' : 'primar'} onClick={() => setAlege(true)}>
              {p ? 'Alege alta' : 'Alege grupa'}
            </Buton>
          </div>
        </section>
        {eroareJos}
      </Cadru>
    )
  }

  if (!data.grupa || alege)
    return (
      <Cadru
        titlu={data.grupa ? 'Schimbă grupa' : 'Alege-ți grupa'}
        descriere={`O salvăm pe contul tău și rămâne aceeași până o schimbi.${data.an_curent ? ` Grupele din ${data.an_curent}.` : ''}`}
      >
        <AlegeGrupa
          initiala={data.invechita ? null : (data.grupa?.slug ?? null)}
          onSalveaza={salveaza}
          onRenunta={data.grupa ? () => setAlege(false) : undefined}
        />
        {eroareJos}
      </Cadru>
    )

  const g = data.grupa
  const antet = (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-ink-muted">
      <span>
        Grupa ta: <span className="text-ink">{g.nume}</span>
        {data.semigrupa && <> · {data.semigrupa.replace('_', ' ')}</>}
      </span>
      <button type="button" onClick={() => setAlege(true)} className="text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
        schimbă grupa
      </button>
      {user?.alege_departament && departamente && departamente.length > 0 && (
        /* voluntarii: departamentul lor (îl schimbă de aici) și trainingurile bifate de admin */
        <span className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
          <AlegeDepartament departamente={departamente} ales={departament} onAlege={alegeDepartament} lucreaza={salveazaDep} />
          {departamente
            .filter((d) => user.traininguri.includes(d.id) && d.id !== departament)
            .map((d) => (
              <span key={d.id} title="Ai făcut trainingul acestui departament">
                <InsignaDepartament d={d} mic />
              </span>
            ))}
        </span>
      )}
      {eroareSalvare && <span className="text-coral">{eroareSalvare}</span>}
    </div>
  )
  return (
    <OrarView
      key={`${g.slug}|${data.semigrupa ?? ''}`}
      context="grupa"
      slug={g.slug}
      semigrupa={data.semigrupa}
      meu={{ antet, onSemigrupa: (s) => salveaza(g.slug, s) }}
    />
  )
}

function Cadru({ titlu = 'Orarul meu', descriere, children }: { titlu?: string; descriere?: string; children: ReactNode }) {
  return (
    <Pagina eticheta={titlu === 'Orarul meu' ? undefined : 'Orarul meu'} titlu={titlu} descriere={descriere}>
      {children}
    </Pagina>
  )
}

type PropsAlegere = {
  initiala: string | null
  onSalveaza: (slug: string, semigrupa: string | null) => void
  onRenunta?: () => void
}

function AlegeGrupa(props: PropsAlegere) {
  const { data, eroare } = useApi<Optiuni>('/api/orar/optiuni')
  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!data) return <SeIncarca />
  if (!data.perioada || data.grupe.length === 0) return <p className="text-sm text-ink-muted">Niciun orar publicat încă.</p>
  return <FormularGrupa o={data} {...props} />
}

function FormularGrupa({ o, initiala, onSalveaza, onRenunta }: PropsAlegere & { o: Optiuni }) {
  const a = useAlegereGrupa(o)
  const [semigrupa, setSemigrupa] = useState('')
  const { setGrupa } = a
  useEffect(() => {
    if (initiala) setGrupa(initiala)
  }, [initiala, setGrupa])

  const semigrupe = o.grupe.find((g) => g.slug === a.grupa)?.semigrupe ?? []
  useEffect(() => {
    if (semigrupa && !semigrupe.includes(semigrupa)) setSemigrupa('')
  }, [semigrupe, semigrupa])

  return (
    <section className="pixel-frame bg-surface p-4 md:p-5">
      <Formular
        buton="Salvează grupa"
        coloane={5}
        disabled={!a.grupa}
        onSubmit={() => onSalveaza(a.grupa, semigrupa || null)}
        extra={
          onRenunta && (
            <button type="button" onClick={onRenunta} className="text-sm text-ink-muted underline decoration-dotted underline-offset-4 hover:text-gold">
              ← renunță
            </button>
          )
        }
      >
        <CampuriGrupa a={a} />
        <Select
          eticheta="Semigrupă"
          valoare={semigrupa}
          onChange={setSemigrupa}
          disabled={semigrupe.length === 0}
          gol={semigrupe.length ? 'toată grupa' : '—'}
          optiuni={semigrupe.map((s) => ({ v: s, t: s.replace('_', ' ') }))}
        />
      </Formular>
    </section>
  )
}
