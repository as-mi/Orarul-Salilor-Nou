/* Termenul-limită al aplicațiilor (#45): API-ul îl dă în UTC; aici se afișează și se alege
   în ora României. */

const FUS = 'Europe/Bucharest'

/* „15 ianuarie 2027, 23:59”, în ora României. */
export function termenRo(iso: string): string {
  return new Date(iso).toLocaleString('ro-RO', { timeZone: FUS, day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

/* Valoarea pentru <input type="datetime-local"> (ora locală a browserului). */
export function inputLocal(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
}

export type Ramas = { zile: number; ore: number; minute: number; secunde: number }

/* Cât mai e până la termen; null = a trecut. */
export function ramas(iso: string, acum: number): Ramas | null {
  const ms = Date.parse(iso) - acum
  if (!(ms > 0)) return null
  const s = Math.floor(ms / 1000)
  return { zile: Math.floor(s / 86400), ore: Math.floor(s / 3600) % 24, minute: Math.floor(s / 60) % 60, secunde: s % 60 }
}
