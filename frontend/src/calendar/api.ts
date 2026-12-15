/* Calendarul ASMI: tipurile răspunsurilor și utilitarele de dată (totul în ora locală,
   datele vin ca „2026-11-26T18:00”, fără fus orar). */

export type Categorie = 'activitate' | 'termen' | 'inscriere' | 'altul' | 'rezervare'
export type TipPublic = 'conectati' | 'an' | 'terminal' | 'rol'

export type PublicEv = { tip: TipPublic; valoare: string; eticheta: string }

export type Eveniment = {
  /* rezervările de săli arătate în calendar au id-uri ca „r12-2026-11-24” (una pe apariție) */
  id: number | string
  rezervare: number | null
  titlu: string
  descriere: string | null
  inceput: string
  sfarsit: string
  toata_ziua: boolean
  loc: string | null
  categorie: Categorie
  public: boolean
  sala: { id: number; nume: string; slug: string } | null
  publicuri: PublicEv[]
}

export type SaptamanaGrila = { luni: string; numar: number | null; paritate: 'SI' | 'SP' | null }

export type Luna = {
  luna: string
  start: string
  sfarsit: string
  saptamani: SaptamanaGrila[]
  evenimente: Eveniment[]
  admin: boolean
}

export const CATEGORII: Record<Categorie, { titlu: string; culoare: string }> = {
  activitate: { titlu: 'Activitate', culoare: 'var(--color-accent)' },
  termen: { titlu: 'Termen', culoare: 'var(--color-coral)' },
  inscriere: { titlu: 'Înscriere', culoare: 'var(--color-grass)' },
  altul: { titlu: 'Altul', culoare: 'var(--color-ink-muted)' },
  rezervare: { titlu: 'Sală rezervată', culoare: 'var(--color-gold)' },
}

export const LUNI = ['ianuarie', 'februarie', 'martie', 'aprilie', 'mai', 'iunie', 'iulie', 'august', 'septembrie', 'octombrie', 'noiembrie', 'decembrie']
export const ZILE_SCURT = ['Lu', 'Ma', 'Mi', 'Jo', 'Vi', 'Sâ', 'Du']
const ZILE_LUNG = ['luni', 'marți', 'miercuri', 'joi', 'vineri', 'sâmbătă', 'duminică']

const pad = (n: number) => String(n).padStart(2, '0')
export const isoZi = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
export const azi = () => isoZi(new Date())
export const lunaCurenta = () => azi().slice(0, 7)

/* „2026-11” ± n luni */
export function adaugaLuna(luna: string, n: number): string {
  const d = new Date(Number(luna.slice(0, 4)), Number(luna.slice(5, 7)) - 1 + n, 1)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`
}

export const titluLuna = (luna: string) => {
  const l = LUNI[Number(luna.slice(5, 7)) - 1]
  return `${l.charAt(0).toUpperCase()}${l.slice(1)} ${luna.slice(0, 4)}`
}

/* zilele grilei, de la `start` la `sfarsit` inclusiv, ca „YYYY-MM-DD” */
export function zileIntre(start: string, sfarsit: string): string[] {
  const zile: string[] = []
  const d = new Date(`${start}T00:00`)
  const fin = new Date(`${sfarsit}T00:00`)
  while (d <= fin) {
    zile.push(isoZi(d))
    d.setDate(d.getDate() + 1)
  }
  return zile
}

/* luni = 0 … duminică = 6 */
export const ziSaptamana = (zi: string) => (new Date(`${zi}T00:00`).getDay() + 6) % 7

export const inZi = (e: Eveniment, zi: string) => e.inceput.slice(0, 10) <= zi && zi <= e.sfarsit.slice(0, 10)

export function dataLunga(zi: string): string {
  const d = new Date(`${zi}T00:00`)
  return `${ZILE_LUNG[(d.getDay() + 6) % 7]}, ${d.getDate()} ${LUNI[d.getMonth()]} ${d.getFullYear()}`
}

/* „joi, 26 noiembrie 2026, 18:00–20:00” sau intervalul complet pentru evenimente lungi */
export function interval(e: Eveniment): string {
  const [z1, o1] = [e.inceput.slice(0, 10), e.inceput.slice(11, 16)]
  const [z2, o2] = [e.sfarsit.slice(0, 10), e.sfarsit.slice(11, 16)]
  if (z1 === z2) return e.toata_ziua ? `${dataLunga(z1)}, toată ziua` : `${dataLunga(z1)}, ${o1}–${o2}`
  return e.toata_ziua ? `${dataLunga(z1)} – ${dataLunga(z2)}` : `${dataLunga(z1)} ${o1} – ${dataLunga(z2)} ${o2}`
}

/* ora de început, afișată doar în prima zi a unui eveniment cu oră */
export const oraScurta = (e: Eveniment, zi: string) =>
  e.toata_ziua || e.inceput.slice(0, 10) !== zi ? '' : e.inceput.slice(11, 16)
