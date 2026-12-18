import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { ChevronIcon } from '../components/icons'
import { api, useApi } from '../lib/http'
import { linkRuta, type Pagina as P } from '../lib/ruta'
import { Buton, Insigna, Mesaj, Pagina, SeIncarca } from '../components/ui'
import type { Activitate, Orar, OrarulMeu, RaspunsGrupaMea, RezervarePublica } from './api'
import { dataLunga } from '../calendar/api'
import { Grila, LegendaMaterii, culoriMaterii, type Context } from './Grila'
import { PanouPersonalizare, Personalizare, usePersonalizare, type Categorie, type StocareCont } from './Personalizare'
import { ButoaneMeu, PanouMeu, etichetaAdaugata, useEditareMeu } from './OrarulMeuEditare'
import { RaporteazaProblema } from './RaporteazaProblema'
import { Exporta } from './Exporta'

type Filtru = 'toate' | 'curenta' | 'SI' | 'SP'

const ETICHETE: Record<Context, string> = { grupa: 'Orarul grupei', sala: 'Orarul sălii', profesor: 'Orarul profesorului' }

/* `meu`: afișat în „Orarul meu” (antet propriu; semigrupa se schimbă pe cont, nu prin URL).
   Orarul vine atunci din `/api/eu/orar`, personalizat pe cont: ore scoase, ore adăugate din
   alte grupe (vezi `OrarulMeuEditare.tsx`).
   `logat`: pe pagina unei grupe apare „Setează ca grupa mea”. */
const FARA_ACTIVITATI: Activitate[] = []

export function OrarView({ context, slug, semigrupa, meu, logat }: {
  context: Context
  slug: string
  semigrupa: string | null
  meu?: { antet: ReactNode; onSemigrupa: (s: string | null) => void }
  logat?: boolean
}) {
  const url = meu
    ? '/api/eu/orar'
    : `/api/orar/${context}/${encodeURIComponent(slug)}${semigrupa ? `?semigrupa=${encodeURIComponent(semigrupa)}` : ''}`
  const { data, setData, eroare } = useApi<Orar | OrarulMeu>(url)
  const [filtru, setFiltru] = useState<Filtru | null>(null)
  const [meniu, setMeniu] = useState<Categorie | null>(null)
  // telefon: tot ce ține de personalizare stă strâns sub „Personalizează”, ca orarul să înceapă sus
  const [personalizez, setPersonalizez] = useState(false)
  const [adaug, setAdaug] = useState<string | null>(null) // „Orarul meu”: panoul „Adaugă ore”

  // „Orarul meu”: alegerile se salvează pe cont, iar răspunsul înlocuiește orarul afișat
  const orarMeu = meu && data && 'lipsa' in data ? data : null
  const [eroareCont, setEroareCont] = useState<string | null>(null)
  const salveaza = useCallback(
    (ascunse: string[], tutoriate_alese: string[]) =>
      void api
        .put<OrarulMeu>('/api/eu/orar/ascunse', { ascunse, tutoriate_alese })
        .then((o) => {
          setData(o)
          setEroareCont(null)
        })
        .catch((e: Error) => setEroareCont(e.message)),
    [setData],
  )
  const contAscunse = orarMeu?.ascunse
  const contAlese = orarMeu?.tutoriate_alese
  const cont = useMemo<StocareCont | undefined>(
    () => (contAscunse && contAlese ? { ascunse: contAscunse, tutoriateAlese: contAlese, salveaza } : undefined),
    [contAscunse, contAlese, salveaza],
  )
  const { ascunse, setAscunse, vizibila, ascunseSalvate, tutoriateAlese } = usePersonalizare(
    slug,
    data?.activitati ?? FARA_ACTIVITATI,
    cont,
  )
  const editare = useEditareMeu(orarMeu, setData, ascunse, setAscunse)
  // culorile vin din tot orarul, ca să nu se schimbe când ascunzi materii
  const culori = useMemo(() => culoriMaterii(data?.activitati ?? []), [data])
  const afisate = useMemo(
    () => (data?.activitati ?? []).filter((a) => context !== 'grupa' || vizibila(a)),
    [data, context, vizibila],
  )

  const curenta = data?.saptamana_curenta ?? null
  const activ: Filtru = filtru ?? (curenta ? 'curenta' : 'toate')
  const estompeaza = (a: Activitate) =>
    activ === 'curenta' ? a.se_tine === false : activ === 'SI' || activ === 'SP' ? !!a.frecventa && a.frecventa !== activ : false

  const filtre: { id: Filtru; t: string }[] = [
    { id: 'toate', t: 'Toate săptămânile' },
    ...(curenta ? [{ id: 'curenta' as Filtru, t: `Săptămâna ${curenta.numar} (${curenta.paritate === 'SI' ? 'impară' : 'pară'})` }] : []),
    { id: 'SI', t: 'Săpt. impare' },
    { id: 'SP', t: 'Săpt. pare' },
  ]

  const scoase = data ? data.activitati.filter((a) => !vizibila(a)).length : 0
  const rezumat = [
    semigrupa ? semigrupa.replace('_', ' ') : data?.semigrupe?.length ? 'toată grupa' : null,
    filtre.find((f) => f.id === activ)?.t.toLowerCase(),
    context === 'grupa' && scoase > 0 ? `${scoase} ${scoase === 1 ? 'oră ascunsă' : 'ore ascunse'}` : null,
    orarMeu && orarMeu.activitati.some((a) => a.adaugata) ? 'ore adăugate' : null,
  ]
    .filter(Boolean)
    .join(' · ')

  return (
    <Pagina
      lat
      eticheta={
        meu ? (
          'Orarul meu'
        ) : (
          <a href={context === 'grupa' ? linkRuta('grupe') : context === 'profesor' ? linkRuta('profesori') : linkRuta('acasa')} className="hover:text-ink">
            ← {ETICHETE[context]}
          </a>
        )
      }
      titlu={data?.titlu ?? '…'}
      descriere={data && `${data.subtitlu} · ${data.perioada.an}, semestrul ${data.perioada.semestru}`}
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : (
        <>
          {meu?.antet}
          {/* „Personalizează”: pe telefon un singur buton care se desface; pe ecranele late, mereu deschis */}
          <div className="print:hidden">
            <button
              type="button"
              onClick={() => setPersonalizez((d) => !d)}
              aria-expanded={personalizez}
              aria-controls="personalizeaza-orar"
              className={`flex min-h-12 w-full items-center justify-between gap-3 px-4 text-left md:hidden ${
                personalizez ? 'pixel-frame-flat bg-surface [--px-c:var(--color-accent)]' : 'pixel-frame-flat bg-surface-2'
              }`}
            >
              <span className="min-w-0">
                <span className="block text-sm font-semibold text-ink">Personalizează</span>
                <span className="block truncate text-xs text-ink-muted">{rezumat}</span>
              </span>
              <ChevronIcon className={`h-3 w-3 shrink-0 ${personalizez ? '-rotate-90' : 'rotate-90'}`} />
            </button>
            <div
              id="personalizeaza-orar"
              className={`${personalizez ? 'block' : 'hidden'} space-y-4 border-x-[3px] border-b-[3px] border-line bg-surface p-3 md:block md:space-y-3 md:border-0 md:bg-transparent md:p-0`}
            >
              {orarMeu && (
                <ButoaneMeu ed={editare} adaug={adaug} setAdaug={setAdaug} onAles={() => setPersonalizez(false)} />
              )}
              <div className="flex flex-col gap-3 md:flex-row md:flex-wrap md:items-center md:gap-x-6">
                {data.semigrupe && data.semigrupe.length > 0 && (
                  <Segmente
                    eticheta="Semigrupa"
                    optiuni={[{ id: '', t: 'Toată grupa' }, ...data.semigrupe.map((s) => ({ id: s, t: s.replace('_', ' ') }))]}
                    activ={semigrupa ?? ''}
                    {...(meu
                      ? { onSelect: (id: string) => meu.onSemigrupa(id || null) }
                      : { link: (id: string) => linkRuta('grupa' as P, slug, { sg: id || null }) })}
                  />
                )}
                <Segmente eticheta="Săptămâna" optiuni={filtre} activ={activ} onSelect={(id) => setFiltru(id as Filtru)} />
              </div>
              {context === 'grupa' && (
                <Personalizare activitati={data.activitati} ascunse={ascunse} deschis={meniu} setDeschis={setMeniu} />
              )}
            </div>
          </div>
          {context === 'grupa' && (
            <PanouPersonalizare
              activitati={data.activitati}
              culori={culori}
              ascunse={ascunse}
              setAscunse={setAscunse}
              slug={slug}
              deschis={meniu}
              setDeschis={setMeniu}
            />
          )}
          {orarMeu && <PanouMeu ed={editare} orar={orarMeu} ascunse={ascunse} adaug={adaug} setAdaug={setAdaug} />}
          {eroareCont && <Mesaj ton="eroare">{eroareCont}</Mesaj>}
          {afisate.length === 0 ? (
            <p className="text-sm text-ink-muted">Nicio activitate în acest semestru.</p>
          ) : (
            /* la „Exportă → PDF” se tipărește doar zona asta (vezi `.tipareste-orar` în index.css) */
            <div id="orar-tiparit">
              <div className="mb-3 hidden print:block">
                <h1 className="text-2xl text-ink">
                  {data.titlu}
                  {semigrupa ? ` · ${semigrupa.replace('_', ' ')}` : ''}
                </h1>
                <p className="text-sm text-ink-muted">
                  {data.subtitlu} · {data.perioada.an}, semestrul {data.perioada.semestru} ·{' '}
                  {filtre.find((f) => f.id === activ)?.t}
                </p>
              </div>
              <section className="pixel-frame overflow-hidden bg-surface">
                <Grila
                  activitati={afisate}
                  culori={culori}
                  context={context}
                  estompeaza={estompeaza}
                  etichete={orarMeu ? etichetaAdaugata : undefined}
                  actiune={orarMeu && editare.editez ? editare.actiune : undefined}
                />
              </section>
            </div>
          )}
          <RaporteazaProblema
            key={`${context}/${slug}`}
            context={context}
            slug={slug}
            activitati={data.activitati}
            logat={!!logat || !!meu}
            langa={
              <>
                {context === 'grupa' && logat && !meu && <SeteazaGrupaMea slug={slug} semigrupa={semigrupa} />}
                <Exporta
                  context={meu ? 'meu' : context}
                  slug={slug}
                  semigrupa={semigrupa}
                  titlu={data.titlu}
                  ascunse={ascunseSalvate}
                  tutoriateAlese={tutoriateAlese}
                />
              </>
            }
          />
          {data.rezervari && data.rezervari.length > 0 && <RezervariSala rezervari={data.rezervari} />}
          <LegendaMaterii activitati={afisate} culori={culori} />
          <p className="text-xs text-ink-muted">
            Fiecare materie are culoarea ei; tipul (curs, seminar, laborator) e scris lângă nume. Activitățile care nu se
            țin în săptămâna aleasă apar estompate.
          </p>
          <p className="text-xs text-ink-muted">
            {afisate.length} activități{afisate.length < data.activitati.length ? ` afișate din ${data.activitati.length}` : ''}{curenta ? '' : ' · săptămâna curentă nu e cunoscută pentru acest semestru'}
            {curenta && !curenta.exact && <Insigna ton="avertisment">număr aproximativ</Insigna>}
          </p>
        </>
      )}
    </Pagina>
  )
}

function Segmente({ eticheta, optiuni, activ, onSelect, link }: {
  eticheta: string
  optiuni: { id: string; t: string }[]
  activ: string
  onSelect?: (id: string) => void
  link?: (id: string) => string
}) {
  const cls = (on: boolean) =>
    `inline-flex min-h-11 items-center px-3 text-sm ${on ? 'pixel-frame-flat bg-accent text-void [--px-c:var(--color-accent-strong)]' : 'bg-surface-2 text-ink-muted hover:text-ink'}`
  return (
    <div role="group" aria-label={eticheta} className="flex flex-wrap items-center gap-2">
      {/* pe telefon eticheta stă deasupra butoanelor */}
      <span className="mr-1 w-full text-xs text-ink-muted md:w-auto">{eticheta}:</span>
      {optiuni.map((o) =>
        link ? (
          <a key={o.id} href={link(o.id)} aria-current={o.id === activ ? 'true' : undefined} className={cls(o.id === activ)}>
            {o.t}
          </a>
        ) : (
          <button key={o.id} type="button" aria-pressed={o.id === activ} onClick={() => onSelect?.(o.id)} className={cls(o.id === activ)}>
            {o.t}
          </button>
        ),
      )}
    </div>
  )
}

/* Pe pagina unei grupe: o salvează (cu semigrupa afișată) ca grupa contului. */
function SeteazaGrupaMea({ slug, semigrupa }: { slug: string; semigrupa: string | null }) {
  const { data, setData } = useApi<RaspunsGrupaMea>('/api/eu/grupa')
  const [eroare, setEroare] = useState<string | null>(null)
  if (!data) return null
  const aceeasi = data.grupa?.slug === slug && !data.invechita && (data.semigrupa ?? null) === (semigrupa ?? null)
  if (aceeasi)
    return (
      <a href={linkRuta('orarul-meu')} className="text-sm text-grass hover:text-gold">
        ✓ grupa ta
      </a>
    )
  const salveaza = () =>
    api
      .put<RaspunsGrupaMea>('/api/eu/grupa', { slug, semigrupa })
      .then((r) => {
        setData(r)
        setEroare(null)
      })
      .catch((e: Error) => setEroare(e.message))
  return (
    <div className="flex items-center gap-3">
      <Buton onClick={salveaza}>Setează ca grupa mea</Buton>
      {eroare && <span className="text-xs text-coral">{eroare}</span>}
    </div>
  )
}

/* Pe orarul unei săli: când mai e ocupată în afara orarului (rezervările arătate aici). */
function RezervariSala({ rezervari }: { rezervari: RezervarePublica[] }) {
  const ro = (iso: string) => iso.split('-').reverse().join('.')
  return (
    <section className="pixel-frame bg-surface p-4">
      <h2 className="hud mb-3 text-xs text-ink-muted">Rezervări în afara orarului · {rezervari.length}</h2>
      <ul className="space-y-1">
        {rezervari.map((r) => {
          const zi = dataLunga(r.data)
          return (
            <li key={r.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 border-l-[3px] border-gold bg-canvas px-3 py-2 text-sm">
              <span className="text-ink">
                {r.repeta_pana ? `în fiecare ${zi.split(',')[0]}, ${ro(r.data)} – ${ro(r.repeta_pana)}` : zi}
                , <span className="font-mono">{r.ora_inceput}–{r.ora_sfarsit}</span>
              </span>
              {r.motiv && <span className="min-w-0 flex-1 text-ink-muted">{r.motiv}</span>}
              {!r.public && (
                <span className="flex flex-wrap gap-1.5">
                  {r.publicuri.map((p) => (
                    <Insigna key={`${p.tip}:${p.valoare}`} ton="avertisment">
                      {p.eticheta}
                    </Insigna>
                  ))}
                </span>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
