import { useCallback, useState } from 'react'
import type { FocusEvent } from 'react'

/* Erorile la câmp din formularul de înscriere (#60): eroarea unui câmp apare după ce studentul l-a
   părăsit (blur) sau după o încercare de trimitere, și dispare imediat ce câmpul devine valid. */

export type Atingere = {
  /** Eroarea câmpului `cheie` se arată (câmpul a fost părăsit sau s-a încercat trimiterea). */
  arata: (cheie: string) => boolean
  /** Câmpul `cheie` a fost părăsit. */
  atinge: (cheie: string) => void
}

export function useAtingere() {
  const [atinse, setAtinse] = useState<ReadonlySet<string>>(new Set())
  const [incercat, setIncercat] = useState(false)
  const atinge = useCallback((cheie: string) => setAtinse((s) => (s.has(cheie) ? s : new Set([...s, cheie]))), [])
  const arata = useCallback((cheie: string) => incercat || atinse.has(cheie), [incercat, atinse])
  return { arata, atinge, incercat, arataToate: () => setIncercat(true) }
}

/**
 * Prop-ul `eroare` pentru `Camp`: undefined fără validare (de exemplu previzualizarea din admin, care
 * păstrează marcajul vechi), altfel mesajul doar dacă trebuie arătat, sau null.
 */
export const eroareCamp = (v: Atingere | undefined, cheie: string, mesaj: string | null): string | null | undefined =>
  v === undefined ? undefined : v.arata(cheie) ? mesaj : null

/** Blur pe un grup (fieldset, listă): marchează grupul doar când focusul iese cu totul din el. */
export const laIesire = (v: Atingere | undefined, cheie: string) => (e: FocusEvent<HTMLElement>) => {
  if (v && !e.currentTarget.contains(e.relatedTarget as Node | null)) v.atinge(cheie)
}

/** După o trimitere refuzată: duce focusul la primul câmp greșit (sau la prima eroare afișată). */
export function laPrimaEroare(radacina: HTMLElement | null) {
  requestAnimationFrame(() => {
    const el = radacina?.querySelector<HTMLElement>('[aria-invalid="true"], [role="alert"]')
    if (!el) return
    el.scrollIntoView({ block: 'center' })
    el.focus({ preventScroll: true })
  })
}
