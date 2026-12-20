import { useEffect, useState } from 'react'
import type { CheiePredefinita } from '../components/tema/predefinite'

/* Tema de azi (fundal și footer), citită o dată pe încărcarea aplicației și împărțită de toate
   componentele. În previzualizare, tema-ciornă din sessionStorage o înlocuiește pe cea din zona
   ei, doar în browserul ăsta: nu se publică nimic. */

export type Zona = 'fundal' | 'footer'
export type Miscare = 'model' | 'traverseaza' | 'balans' | 'static'

export type TemaPublica = {
  id: number | null
  nume: string
  zona: Zona
  sursa: 'predefinit' | 'imagine'
  cheie_predefinita: CheiePredefinita | null
  imagine: { url: string; latime: number; inaltime: number } | null
  text: string | null
  /* doar pe footer: unde duce un click pe desen */
  link?: string | null
  miscare: Miscare
  directie: 'stanga' | 'dreapta'
  durata_s: number
  inaltime_px: number
  estompare: number
}

export type TemeZi = { fundal: TemaPublica | null; footer: TemaPublica | null }

const CHEIE = 'orar:previzualizare-tema'
const EVENIMENT = 'orar:tema'
const GOL: TemeZi = { fundal: null, footer: null }

let cerere: Promise<TemeZi> | null = null
let proaspat = false
let ziua = ziLocala()

/* Data de azi în ora locală (nu UTC: între 00:00 și 02:00 UTC ar fi încă „ieri”). */
export function ziLocala(d = new Date()): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function incarca(): Promise<TemeZi> {
  // după o salvare din panou, ocolim cache-ul browserului (ruta publică e ținută 5 minute)
  const init: RequestInit = { credentials: 'same-origin', ...(proaspat ? { cache: 'no-cache' } : {}) }
  proaspat = false
  cerere ??= fetch('/api/interfata', init)
    .then((r) => (r.ok ? (r.json() as Promise<TemeZi>) : GOL))
    .catch(() => GOL)
  return cerere
}

function citestePrevizualizarea(): TemaPublica | null {
  try {
    const v = sessionStorage.getItem(CHEIE)
    if (!v) return null
    const t = JSON.parse(v) as Partial<TemaPublica>
    // o ciornă rămasă de la altă versiune a aplicației nu trebuie să strice pagina
    const buna = (t.zona === 'fundal' || t.zona === 'footer') && typeof t.nume === 'string' && typeof t.inaltime_px === 'number'
    return buna ? (t as TemaPublica) : null
  } catch {
    return null
  }
}

export function previzualizeaza(t: TemaPublica) {
  sessionStorage.setItem(CHEIE, JSON.stringify(t))
  window.dispatchEvent(new Event(EVENIMENT))
}

export function iesiDinPrevizualizare() {
  sessionStorage.removeItem(CHEIE)
  window.dispatchEvent(new Event(EVENIMENT))
}

/* După ce panoul salvează o temă: citim din nou tema de azi. */
export function reincarcaInterfata() {
  cerere = null
  proaspat = true
  window.dispatchEvent(new Event(EVENIMENT))
}

export function useInterfata(): TemeZi & { previzualizare: TemaPublica | null } {
  const [teme, setTeme] = useState<TemeZi>(GOL)
  const [prev, setPrev] = useState<TemaPublica | null>(citestePrevizualizarea)

  useEffect(() => {
    let activ = true
    const actualizeaza = () => {
      setPrev(citestePrevizualizarea())
      incarca().then((t) => activ && setTeme(t))
    }
    actualizeaza()
    window.addEventListener(EVENIMENT, actualizeaza)
    // un tab lăsat deschis peste noapte: la miezul nopții se poate schimba tema
    const ceas = window.setInterval(() => {
      if (ziLocala() !== ziua) {
        ziua = ziLocala()
        reincarcaInterfata()
      }
    }, 10 * 60_000)
    return () => {
      activ = false
      window.removeEventListener(EVENIMENT, actualizeaza)
      window.clearInterval(ceas)
    }
  }, [])

  return { ...teme, ...(prev ? { [prev.zona]: prev } : {}), previzualizare: prev }
}
