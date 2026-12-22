import { useEffect, useState } from 'react'

/* Departamentele voluntarilor (Design & PR, Educațional…), cu culoarea din „Customizează
   interfața”. Citite o dată pe încărcarea aplicației și împărțite de toate componentele; după o
   modificare din panou, `reincarcaDepartamentele()` le citește din nou peste tot. */

export type Departament = { id: number; cheie: string; nume: string; culoare: string; ordine: number; activ: boolean }

const EVENIMENT = 'orar:departamente'
let cerere: Promise<Departament[]> | null = null

function incarca(): Promise<Departament[]> {
  cerere ??= fetch('/api/interfata/departamente', { credentials: 'same-origin', cache: 'no-cache' })
    .then((r) => (r.ok ? (r.json() as Promise<Departament[]>) : []))
    .catch(() => [])
  return cerere
}

export function reincarcaDepartamentele() {
  cerere = null
  window.dispatchEvent(new Event(EVENIMENT))
}

export function useDepartamente(): Departament[] | null {
  const [lista, setLista] = useState<Departament[] | null>(null)
  useEffect(() => {
    let viu = true
    const citeste = () => void incarca().then((l) => viu && setLista(l))
    citeste()
    window.addEventListener(EVENIMENT, citeste)
    return () => {
      viu = false
      window.removeEventListener(EVENIMENT, citeste)
    }
  }, [])
  return lista
}
