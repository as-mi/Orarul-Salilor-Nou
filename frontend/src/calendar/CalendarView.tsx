import type { ReactNode } from 'react'
import { useApi } from '../lib/http'
import { linkRuta, navigheaza } from '../lib/ruta'
import { ChevronIcon } from '../components/icons'
import { Mesaj, Pagina, SeIncarca } from '../components/ui'
import { adaugaLuna, lunaCurenta, titluLuna, type Luna } from './api'
import { GrilaLuna } from './GrilaLuna'

const LUNA = /^\d{4}-\d{2}$/

/* Pagina publică /calendar?luna=2026-11. Evenimentele private apar doar celor din grupurile
   lor (anul din „Orarul meu”, rolurile din contul ASMI); serverul face filtrarea. */
export function CalendarView({ params, logat }: { params: URLSearchParams; logat: boolean }) {
  const ceruta = params.get('luna') ?? ''
  const luna = LUNA.test(ceruta) ? ceruta : lunaCurenta()
  const { data, eroare } = useApi<Luna>(`/api/calendar?luna=${luna}`)
  const mergi = (l: string) => navigheaza(linkRuta('calendar', null, { luna: l === lunaCurenta() ? null : l }), { inlocuieste: true })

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
      <NavLuna luna={luna} onLuna={mergi} />
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? <SeIncarca /> : <GrilaLuna luna={data} />}
    </Pagina>
  )
}

/* ‹ Noiembrie 2026 › · azi */
export function NavLuna({ luna, onLuna, extra }: { luna: string; onLuna: (l: string) => void; extra?: ReactNode }) {
  const buton =
    'pixel-frame pixel-press flex h-11 w-11 items-center justify-center bg-surface-2 text-ink-muted hover:text-accent hover:[--px-c:var(--color-accent)]'
  return (
    <div className="flex flex-wrap items-center gap-3">
      <button type="button" onClick={() => onLuna(adaugaLuna(luna, -1))} className={buton} aria-label="Luna trecută">
        <ChevronIcon className="h-4 w-4 rotate-180" />
      </button>
      <h2 className="pixel-title min-w-48 text-center text-2xl text-ink" aria-live="polite">
        {titluLuna(luna)}
      </h2>
      <button type="button" onClick={() => onLuna(adaugaLuna(luna, 1))} className={buton} aria-label="Luna viitoare">
        <ChevronIcon className="h-4 w-4" />
      </button>
      {luna !== lunaCurenta() && (
        <button type="button" onClick={() => onLuna(lunaCurenta())} className="text-sm text-accent underline decoration-dotted underline-offset-4 hover:text-accent-strong">
          azi
        </button>
      )}
      {extra && <div className="ml-auto">{extra}</div>}
    </div>
  )
}
