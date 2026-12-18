import { useState, type ReactNode } from 'react'
import { useApi } from '../lib/http'
import { linkRuta, navigheaza } from '../lib/ruta'
import { ChevronIcon } from '../components/icons'
import { Mesaj, Pagina, SeIncarca } from '../components/ui'
import { CATEGORII, adaugaLuna, azi, interval, locScurt, lunaCurenta, titluLuna, type Eveniment, type Luna } from './api'
import { ExportaCalendar } from './ExportaCalendar'
import { Fereastra } from './Fereastra'
import { DetaliiEveniment } from './GrilaLuna'
import { GrilaLuna } from './GrilaLuna'

const LUNA = /^\d{4}-\d{2}$/

/* Pagina publică /calendar?luna=2026-11[&e=12]. Evenimentele private apar doar celor din grupurile
   lor (anul și specializarea din „Orarul meu”, rolurile din contul ASMI); serverul face filtrarea.
   `e` deschide direct un eveniment (linkul „Copiază linkul”). */
export function CalendarView({ params, logat }: { params: URLSearchParams; logat: boolean }) {
  const ceruta = params.get('luna') ?? ''
  const luna = LUNA.test(ceruta) ? ceruta : lunaCurenta()
  const { data, eroare } = useApi<Luna>(`/api/calendar?luna=${luna}`)
  const deschis = params.get('e')
  const mergi = (l: string) => navigheaza(linkRuta('calendar', null, { luna: l === lunaCurenta() ? null : l }), { inlocuieste: true })
  const inchide = () => navigheaza(linkRuta('calendar', null, { luna: luna === lunaCurenta() ? null : luna }), { inlocuieste: true })

  return (
    <Pagina
      lat
      eticheta="Calendar ASMI"
      titlu="Calendar ASMI"
      descriere={
        <>
          Evenimentele Asociației Studenților la Matematică și Informatică: activități, termene și perioade de înscriere.
          {!logat && ' Conectează-te ca să vezi și evenimentele pentru anul sau grupul tău.'}
        </>
      }
    >
      {data?.fara_grupa && (
        <Mesaj ton="avertisment">
          Unele evenimente sunt doar pentru anumiți ani sau specializări.{' '}
          <a href={linkRuta('acasa')} className="underline decoration-dotted underline-offset-4">
            Alege-ți grupa
          </a>{' '}
          și setează-o ca „Orarul meu” ca să le vezi și pe ale tale.
        </Mesaj>
      )}
      {luna === lunaCurenta() && <Urmeaza luna={data} />}
      <NavLuna luna={luna} onLuna={mergi} extra={<ExportaCalendar />} />
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? <SeIncarca /> : <GrilaLuna luna={data} deschis={deschis} onInchis={inchide} />}
    </Pagina>
  )
}

/* ‹ Noiembrie 2026 › · azi */
export function NavLuna({ luna, onLuna, extra }: { luna: string; onLuna: (l: string) => void; extra?: ReactNode }) {
  const buton =
    'pixel-frame pixel-press flex h-11 w-11 items-center justify-center bg-surface-2 text-ink-muted hover:text-accent hover:[--px-c:var(--color-accent)]'
  return (
    /* `@container`: butonul din `extra` stă pe rândul lunii doar dacă rândul e destul de lat (≥ 42rem);
       altfel trece dedesubt, pe toată lățimea — nu rămâne singur, înghesuit într-un colț */
    <div className="@container">
    <div className="flex flex-wrap items-center gap-3">
      {/* luna: pe rând îngust, pe toată lățimea (ca butonul de dedesubt), cu săgețile la margini */}
      <div className="flex w-full items-center gap-3 @2xl:w-auto">
        <button type="button" onClick={() => onLuna(adaugaLuna(luna, -1))} className={buton} aria-label="Luna trecută">
          <ChevronIcon className="h-4 w-4 rotate-180" />
        </button>
        <div className="flex min-w-0 flex-1 items-center justify-center gap-3 @2xl:min-w-48 @2xl:flex-none">
          <h2 className="pixel-title text-center text-2xl text-ink" aria-live="polite">
            {titluLuna(luna)}
          </h2>
          {luna !== lunaCurenta() && (
            <button type="button" onClick={() => onLuna(lunaCurenta())} className="text-sm text-accent underline decoration-dotted underline-offset-4 hover:text-accent-strong">
              azi
            </button>
          )}
        </div>
        <button type="button" onClick={() => onLuna(adaugaLuna(luna, 1))} className={buton} aria-label="Luna viitoare">
          <ChevronIcon className="h-4 w-4" />
        </button>
      </div>
      {extra && <div className="basis-full @2xl:ml-auto @2xl:basis-auto">{extra}</div>}
    </div>
    </div>
  )
}

const URMEAZA = 5

/* „Urmează”: următoarele evenimente (din luna aceasta și următoarea), ca să nu le cauți în grilă.
   Doar pe ecranele late: pe telefon, agenda lunii începe oricum de azi. */
function Urmeaza({ luna }: { luna: Luna | null }) {
  const urmatoarea = useApi<Luna>(`/api/calendar?luna=${adaugaLuna(lunaCurenta(), 1)}`)
  const [deschis, setDeschis] = useState<Eveniment | null>(null)
  if (!luna) return null
  const acum = `${azi()}T00:00`
  const vazute = new Set<string>()
  const evs = [...luna.evenimente, ...(urmatoarea.data?.evenimente ?? [])]
    .filter((e) => e.rezervare === null && e.sfarsit >= acum && !vazute.has(String(e.id)) && vazute.add(String(e.id)))
    .slice(0, URMEAZA)
  if (evs.length === 0) return null
  return (
    <section className="pixel-frame hidden bg-surface p-3 md:block" aria-labelledby="urmeaza">
      <h2 id="urmeaza" className="hud mb-2 text-xs text-ink-muted">
        Urmează
      </h2>
      <ul className="divide-y-2 divide-line">
        {evs.map((e) => (
          <li key={e.id}>
            <button
              type="button"
              onClick={() => setDeschis(e)}
              className="flex w-full flex-col gap-0.5 border-l-[3px] py-2 pl-3 text-left hover:bg-surface-2 sm:flex-row sm:items-baseline sm:gap-3"
              style={{ borderLeftColor: CATEGORII[e.categorie].culoare }}
            >
              <span className="font-semibold text-ink">{e.titlu}</span>
              <span className="text-sm text-ink-muted">
                {interval(e)}
                {locScurt(e) && ` · ${locScurt(e)}`}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <Fereastra titlu={deschis?.titlu ?? ''} deschisa={deschis !== null} onInchide={() => setDeschis(null)}>
        {deschis && <DetaliiEveniment e={deschis} />}
      </Fereastra>
    </section>
  )
}
