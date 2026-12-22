import { useState, type ReactNode } from 'react'
import { useApi } from '../lib/http'
import { poate, type UserInfo } from '../lib/api'
import { EditorEveniment } from '../admin/calendar/CalendarAdminView'
import { linkRuta, navigheaza } from '../lib/ruta'
import { ChevronIcon } from '../components/icons'
import { Buton, Mesaj, Pagina, SeIncarca } from '../components/ui'
import { adaugaLuna, culoareEveniment, azi, interval, locScurt, lunaCurenta, titluLuna, type Eveniment, type Luna } from './api'
import { ExportaCalendar } from './ExportaCalendar'
import { ImportaCalendar } from './ImportaCalendar'
import { DepartamenteEveniment } from '../components/Departament'
import { Fereastra } from './Fereastra'
import { DetaliiEveniment } from './GrilaLuna'
import { GrilaLuna } from './GrilaLuna'

const LUNA = /^\d{4}-\d{2}$/

/* Pagina publică /calendar?luna=2026-11[&e=12]. Evenimentele private apar doar celor din grupurile
   lor (anul și specializarea din „Orarul meu”, rolurile din contul ASMI); serverul face filtrarea.
   `e` deschide direct un eveniment (linkul „Copiază linkul”).
   Cine poate adăuga evenimente (CDDD, permisiunea `evenimente`) alege o zi din grilă și apasă
   „Adaugă eveniment”, sub „Exportă calendarul”: același formular ca în panou. Iconița de lângă
   importă evenimente dintr-un CSV sau ICS (`ImportaCalendar`). */
export function CalendarView({ params, user }: { params: URLSearchParams; user: UserInfo | null }) {
  const logat = !!user
  const ceruta = params.get('luna') ?? ''
  const luna = LUNA.test(ceruta) ? ceruta : lunaCurenta()
  const { data, eroare, reincarca } = useApi<Luna>(`/api/calendar?luna=${luna}`)
  const planifica = poate(user, 'evenimente')
  const [ales, setAles] = useState<string | null>(null)
  const [nou, setNou] = useState<string | null>(null)
  const [modificat, setModificat] = useState<Eveniment | null>(null)
  const modifica = planifica ? setModificat : undefined
  // ziua aleasă ține de luna afișată; altfel azi (în luna curentă) sau prima zi a lunii
  const zi = ales?.startsWith(luna) ? ales : luna === lunaCurenta() ? azi() : `${luna}-01`
  const deschis = params.get('e')
  const mergi = (l: string) => navigheaza(linkRuta('calendar', null, { luna: l === lunaCurenta() ? null : l }), { inlocuieste: true })
  const inchide = () => navigheaza(linkRuta('calendar', null, { luna: luna === lunaCurenta() ? null : luna }), { inlocuieste: true })

  return (
    <Pagina
      lat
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
      <NavLuna
        luna={luna}
        onLuna={mergi}
        extra={
          planifica ? (
            /* telefon și tabletă: unul sub altul, pe toată lățimea; desktop: unul după altul */
            <div className="grid gap-4 @2xl:grid-flow-col @2xl:items-start @2xl:gap-3">
              <ExportaCalendar />
              {/* `relative`: meniul importului se deschide sub tot rândul (pe telefon, cât rândul) */}
              <div className="relative flex gap-2">
                <Buton varianta="primar" className="min-w-0 flex-1" onClick={() => setNou(zi)} title="Alege o zi din calendar, apoi apasă aici">
                  + Adaugă eveniment
                  <span className="font-normal opacity-80">· {ziScurta(zi)}</span>
                </Buton>
                <ImportaCalendar onImportat={reincarca} />
              </div>
            </div>
          ) : (
            <ExportaCalendar />
          )
        }
      />
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : (
        <GrilaLuna luna={data} deschis={deschis} onInchis={inchide} onModifica={modifica} {...(planifica ? { ales: zi, onAlege: setAles } : {})} />
      )}
      {luna === lunaCurenta() && <Urmeaza luna={data} onModifica={modifica} />}
      {planifica && (
        <EditorEveniment
          zi={nou}
          eveniment={modificat}
          onInchide={() => {
            setNou(null)
            setModificat(null)
          }}
          onSalvat={() => {
            setNou(null)
            setModificat(null)
            reincarca()
          }}
        />
      )}
    </Pagina>
  )
}

/* „18 dec.” */
const ziScurta = (zi: string) => new Date(`${zi}T12:00`).toLocaleDateString('ro-RO', { day: 'numeric', month: 'short' })

/* ‹ Noiembrie 2026 › · azi */
export function NavLuna({ luna, onLuna, extra }: { luna: string; onLuna: (l: string) => void; extra?: ReactNode }) {
  const buton =
    'pixel-frame pixel-press flex h-11 w-11 items-center justify-center bg-surface-2 text-ink-muted hover:text-accent hover:[--px-c:var(--color-accent)]'
  const azi_ = (
    <button
      type="button"
      onClick={() => onLuna(lunaCurenta())}
      className={buton.replace('w-11', 'px-3') + ' shrink-0 text-sm font-semibold'}
      aria-label="Înapoi la luna curentă"
    >
      Azi
    </button>
  )
  return (
    /* `@container`: butonul din `extra` stă pe rândul lunii doar dacă rândul e destul de lat (≥ 42rem);
       altfel trece dedesubt, pe toată lățimea — nu rămâne singur, înghesuit într-un colț */
    <div className="@container">
    <div className="flex flex-wrap items-center gap-3">
      {/* luna: pe rând îngust, pe toată lățimea (ca butonul de dedesubt), cu săgețile la margini */}
      <div className="flex w-full items-center gap-3 @2xl:w-auto">
        {/* „Azi”, ca săgețile, de partea spre care e luna curentă: în stânga dacă te uiți în viitor,
            în dreapta dacă te uiți în trecut */}
        {luna > lunaCurenta() && azi_}
        <button type="button" onClick={() => onLuna(adaugaLuna(luna, -1))} className={buton} aria-label="Luna trecută">
          <ChevronIcon className="h-4 w-4 rotate-180" />
        </button>
        <h2
          className={`pixel-title min-w-0 flex-1 whitespace-nowrap text-center text-ink @2xl:min-w-48 @2xl:flex-none @2xl:text-2xl ${
            luna === lunaCurenta() ? 'text-2xl' : 'text-lg @sm:text-xl'
          }`}
          aria-live="polite"
        >
          {titluLuna(luna)}
        </h2>
        <button type="button" onClick={() => onLuna(adaugaLuna(luna, 1))} className={buton} aria-label="Luna viitoare">
          <ChevronIcon className="h-4 w-4" />
        </button>
        {luna < lunaCurenta() && azi_}
      </div>
      {extra && <div className="basis-full @2xl:ml-auto @2xl:basis-auto">{extra}</div>}
    </div>
    </div>
  )
}

const URMEAZA = 5

/* „Urmează”: următoarele evenimente (din luna aceasta și următoarea), ca să nu le cauți în grilă.
   Pe telefon: titlul, dedesubt data și locul. */
function Urmeaza({ luna, onModifica }: { luna: Luna | null; onModifica?: (e: Eveniment) => void }) {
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
    <section className="pixel-frame bg-surface p-3" aria-labelledby="urmeaza">
      <h2 id="urmeaza" className="hud mb-2 text-xs text-ink-muted">
        Urmează
      </h2>
      <ul className="divide-y-2 divide-line">
        {evs.map((e) => (
          <li key={e.id}>
            <button
              type="button"
              onClick={() => setDeschis(e)}
              className="flex min-h-11 w-full items-start gap-2.5 py-2 pl-1 text-left hover:bg-surface-2 sm:items-center sm:gap-3"
            >
              <span aria-hidden="true" className="mt-1.5 h-2.5 w-2.5 shrink-0 sm:mt-0" style={{ background: culoareEveniment(e) }} />
              <span className="flex min-w-0 flex-1 flex-col gap-0.5 sm:flex-row sm:flex-wrap sm:items-baseline sm:gap-x-3">
                <span className="break-words font-semibold text-ink">{e.titlu}</span>
                <span className="text-sm text-ink-muted">
                  {interval(e)}
                  {locScurt(e) && ` · ${locScurt(e)}`}
                </span>
                {!e.public && (
                  <span className="mt-1 sm:mt-0">
                    <DepartamenteEveniment publicuri={e.publicuri} />
                  </span>
                )}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <Fereastra titlu={deschis?.titlu ?? ''} banner={deschis?.banner} deschisa={deschis !== null} onInchide={() => setDeschis(null)}>
        {deschis && (
          <DetaliiEveniment
            e={deschis}
            onModifica={
              onModifica &&
              (() => {
                setDeschis(null)
                onModifica(deschis)
              })
            }
          />
        )}
      </Fereastra>
    </section>
  )
}
