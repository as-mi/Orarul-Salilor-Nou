import type { Contact } from './ContactTutor'
import type { Alese } from './Materii'
import type { Raspunsuri, SlotDisponibilitate } from './api'

/* Ciorna formularului de înscriere, ținută în browser (localStorage) până la trimitere (#49): cine
   iese din formular și revine își găsește răspunsurile. Cheia ține de campanie și de cont. */

export type Ciorna = {
  raspunsuri: Raspunsuri
  alese: Alese
  sloturi: SlotDisponibilitate[]
  contact: Contact
  predaEngleza: boolean
  idGrupa: number | null
  /** Când a fost salvată (ISO). */
  salvata: string
}

export const cheieCiorna = (idCampanie: number, cont: string | null) => `tutoriate-ciorna-${idCampanie}-${cont ?? 'anonim'}`

export function citesteCiorna(cheie: string): Ciorna | null {
  try {
    const text = localStorage.getItem(cheie)
    if (!text) return null
    const c = JSON.parse(text) as Partial<Ciorna>
    if (typeof c.salvata !== 'string' || !c.contact || !c.alese || !Array.isArray(c.sloturi)) return null
    return c as Ciorna
  } catch {
    return null
  }
}

export function scrieCiorna(cheie: string, c: Omit<Ciorna, 'salvata'>): void {
  try {
    localStorage.setItem(cheie, JSON.stringify({ ...c, salvata: new Date().toISOString() }))
  } catch {
    // stocare plină sau dezactivată: formularul merge și fără ciornă
  }
}

export function stergeCiorna(cheie: string): void {
  try {
    localStorage.removeItem(cheie)
  } catch {
    // nimic de șters
  }
}
