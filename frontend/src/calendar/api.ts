/* Calendarul ASMI: tipurile răspunsurilor și utilitarele de dată (totul în ora locală,
   datele vin ca „2026-11-26T18:00”, fără fus orar). */

export type Categorie = 'activitate' | 'termen' | 'inscriere' | 'sedinta' | 'iesire' | 'bootcamp' | 'altul' | 'rezervare' | 'academic'
/* `dep`: voluntarii unui departament (valoare = cheia lui) și cei cu trainingul lui */
export type TipPublic = 'conectati' | 'studenti' | 'an' | 'terminal' | 'spec' | 'rol' | 'dep'
export type TipLoc = 'sala' | 'online' | 'extern'

export type PublicEv = { tip: TipPublic; valoare: string; eticheta: string }

export type Eveniment = {
  /* rezervările de săli arătate în calendar au id-uri ca „r12-2026-11-24” (una pe apariție) */
  id: number | string
  rezervare: number | null
  /* vacanță / sesiune / zi liberă din structura anului universitar (nu se modifică din calendar) */
  structura?: number
  titlu: string
  descriere: string | null
  inceput: string
  sfarsit: string
  toata_ziua: boolean
  /* „sala” (atunci vine `sala`), „online” (loc = platforma, link_loc = linkul de intrare),
     „extern” (loc = adresa, link_loc = harta) sau null */
  tip_loc: TipLoc | null
  loc: string | null
  link_loc: string | null
  /* pagina cu mai multe detalii */
  link: string | null
  categorie: Categorie
  public: boolean
  /* culoarea aleasă (#rrggbb); fără ea, culoarea categoriei */
  culoare?: string | null
  /* se repetă în fiecare an; aparițiile din anii de după au `an_repetare` și datele originale în *_original */
  repeta_anual?: boolean
  an_repetare?: number
  inceput_original?: string
  sfarsit_original?: string
  sala: { id: number; nume: string; slug: string } | null
  publicuri: PublicEv[]
  /* imaginea arătată în locul titlului, în fereastra evenimentului */
  banner?: Banner | null
  /* doar ora de început (sfârșitul e egal cu începutul) */
  fara_sfarsit?: boolean
}

export type Banner = { id: number; url: string; latime: number; inaltime: number }

export type SaptamanaGrila = { luni: string; numar: number | null; paritate: 'SI' | 'SP' | null }

export type Luna = {
  luna: string
  start: string
  sfarsit: string
  saptamani: SaptamanaGrila[]
  evenimente: Eveniment[]
  admin: boolean
  fara_grupa?: boolean
}

export const CATEGORII: Record<Categorie, { titlu: string; culoare: string }> = {
  activitate: { titlu: 'Activitate', culoare: 'var(--color-accent)' },
  termen: { titlu: 'Termen', culoare: 'var(--color-coral)' },
  inscriere: { titlu: 'Înscriere', culoare: 'var(--color-grass)' },
  sedinta: { titlu: 'Ședință', culoare: 'var(--color-accent-strong)' },
  iesire: { titlu: 'Ieșire', culoare: '#fb923c' },
  bootcamp: { titlu: 'Bootcamp', culoare: '#a78bfa' },
  altul: { titlu: 'Altul', culoare: 'var(--color-ink-muted)' },
  rezervare: { titlu: 'Sală rezervată', culoare: 'var(--color-gold)' },
  academic: { titlu: 'Anul universitar', culoare: '#2dd4bf' },
}

/* Culoarea unui eveniment: cea aleasă pentru el sau a categoriei. */
export const culoareEveniment = (e: Pick<Eveniment, 'culoare' | 'categorie'>) => e.culoare || CATEGORII[e.categorie].culoare

/* Culorile propuse în formular (hex: se salvează ca atare). */
export const CULORI_PROPUSE = ['#38bdf8', '#2563eb', '#a78bfa', '#f472b6', '#f87171', '#fb923c', '#facc15', '#4ade80', '#2dd4bf', '#94a3b8']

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
  if (e.fara_sfarsit) return `${dataLunga(z1)}, de la ${o1}`
  if (z1 === z2) return e.toata_ziua ? `${dataLunga(z1)}, toată ziua` : `${dataLunga(z1)}, ${o1}–${o2}`
  return e.toata_ziua ? `${dataLunga(z1)} – ${dataLunga(z2)}` : `${dataLunga(z1)} ${o1} – ${dataLunga(z2)} ${o2}`
}

/* ora de început, afișată doar în prima zi a unui eveniment cu oră */
export const oraScurta = (e: Eveniment, zi: string) =>
  e.toata_ziua || e.inceput.slice(0, 10) !== zi ? '' : e.inceput.slice(11, 16)

/* Harta locului: linkul pus de organizator sau o căutare pe Google Maps după adresă. */
export function linkHarta(e: Eveniment): string | null {
  if (e.tip_loc !== 'extern' || !e.loc) return null
  return e.link_loc || `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(e.loc)}`
}

/* Linkul de distribuit: /calendar?luna=2026-11&e=12 deschide direct evenimentul. */
export const linkEveniment = (e: Eveniment) =>
  `${location.origin}/calendar?luna=${e.inceput.slice(0, 7)}&e=${encodeURIComponent(String(e.id))}`

/* Unde, pe un rând: sala, „Online · Google Meet”, adresa. */
export function locScurt(e: Eveniment): string | null {
  if (e.sala) return `Sala ${e.sala.nume}`
  if (e.tip_loc === 'online') return e.loc ? `Online · ${e.loc}` : 'Online'
  return e.loc
}

/* „Adaugă în Google Calendar”: șablon de eveniment, cu ora locală a Bucureștiului. */
export function linkGoogleCalendar(e: Eveniment): string {
  const compact = (s: string) => s.replace(/[-:]/g, '')
  let dates: string
  if (e.toata_ziua) {
    const d = new Date(`${e.sfarsit.slice(0, 10)}T00:00`)
    d.setDate(d.getDate() + 1)
    dates = `${compact(e.inceput.slice(0, 10))}/${compact(isoZi(d))}`
  } else {
    dates = `${compact(e.inceput)}00/${compact(e.sfarsit)}00`
  }
  const detalii = [e.descriere, e.link && `Detalii: ${e.link}`, e.tip_loc === 'online' && e.link_loc && `Link de intrare: ${e.link_loc}`, linkEveniment(e)]
    .filter(Boolean)
    .join('\n\n')
  const q = new URLSearchParams({ action: 'TEMPLATE', text: e.titlu, dates, ctz: 'Europe/Bucharest', details: detalii })
  const loc = e.tip_loc === 'online' ? e.link_loc || locScurt(e) : locScurt(e)
  if (loc) q.set('location', loc)
  return `https://calendar.google.com/calendar/render?${q.toString()}`
}

const TIPURI_STUDENTI: TipPublic[] = ['studenti', 'an', 'terminal', 'spec']
const lista = (xs: string[]) => (xs.length <= 1 ? xs.join('') : `${xs.slice(0, -1).join(', ')} sau ${xs[xs.length - 1]}`)

/* „studenții de la CTI sau INFO, din licență anul 1; Voluntari ASMI; voluntarii de la Design & PR”
   (numele departamentelor din lista lor, dacă e dată; altfel cheia) */
export function rezumatPublicuri(publicuri: PublicEv[], departamente?: { cheie: string; nume: string }[] | null): string {
  const parti: string[] = []
  if (publicuri.some((p) => TIPURI_STUDENTI.includes(p.tip))) {
    const spec = publicuri.filter((p) => p.tip === 'spec').map((p) => p.eticheta)
    const ani = publicuri.filter((p) => p.tip === 'an' || p.tip === 'terminal').map((p) => p.eticheta.toLowerCase())
    parti.push(`studenții${spec.length ? ` de la ${lista(spec)}` : ''}${ani.length ? `${spec.length ? ',' : ''} din ${lista(ani)}` : ''}`)
  }
  for (const p of publicuri.filter((x) => x.tip === 'rol')) parti.push(p.eticheta)
  const dep = publicuri.filter((p) => p.tip === 'dep').map((p) => departamente?.find((d) => d.cheie === p.valoare)?.nume ?? p.valoare)
  if (dep.length) parti.push(`voluntarii de la ${lista(dep)}`)
  if (publicuri.some((p) => p.tip === 'conectati')) parti.push('toți cei conectați')
  return parti.join('; ')
}

/* „1 student” / „5 studenți” / „20 de studenți” */
export function cuNumar(n: number, unu: string, multi: string): string {
  if (n === 1) return `1 ${unu}`
  const r = n % 100
  return `${n.toLocaleString('ro-RO')}${r === 0 || r >= 20 ? ' de' : ''} ${multi}`
}
