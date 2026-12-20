import type { CSSProperties } from 'react'
import type { TemaPublica, Zona } from '../../lib/interfata'
import { PLUTIRE, spritePredefinit } from './predefinite'

/* Cum se desenează o temă: o imagine de fundal (desenul predefinit ca SVG sau imaginea
   încărcată) plus clasele de mișcare din index.css. Același strat merge pe banda footerului, pe
   fundalul paginii și în previzualizarea din panou. null = aspectul implicit (valuri / stele). */
export function stratTema(t: TemaPublica | null, zona: Zona): { className: string; style: CSSProperties } | null {
  if (!t) return null
  const spreStanga = t.directie === 'stanga'
  let url: string
  let latime: number
  let inaltime: number
  let oglindaElement = false
  if (t.sursa === 'predefinit') {
    if (!t.cheie_predefinita) return null
    const s = spritePredefinit(t.cheie_predefinita, t.text, spreStanga && t.miscare !== 'model')
    if (!s) return null
    ;({ url, latime, inaltime } = s)
  } else {
    // doar imaginile servite de noi; orice altă adresă (o ciornă alterată) e ignorată
    if (!t.imagine || !t.imagine.url.startsWith('/api/interfata/fisier/')) return null
    // adresa vine de la server (/api/interfata/fisier/…); ghilimelele nu au ce căuta în ea
    url = `url("${t.imagine.url.replace(/["\\\n]/g, '')}")`
    ;({ latime, inaltime } = t.imagine)
    // o imagine nu se poate oglindi ca fundal: în footer întoarcem toată banda
    oglindaElement = zona === 'footer' && spreStanga && t.miscare === 'traverseaza'
  }

  const h = t.inaltime_px
  const lat = Math.max(1, Math.round((h * latime) / inaltime))
  const jos = zona === 'footer'
  const ninge = t.cheie_predefinita === 'zapada'
  // frunzele, petalele, licuricii: plutesc în diagonală (vezi PLUTIRE)
  const plutire = t.sursa === 'predefinit' && t.cheie_predefinita ? PLUTIRE[t.cheie_predefinita] : undefined

  const clase: string[] = []
  let repeta = 'no-repeat'
  let marime = `${lat}px ${h}px`
  let x = 'center'
  let y = jos ? '100%' : '24px'
  if (t.miscare === 'traverseaza') {
    clase.push('tema-traverseaza')
    if (spreStanga && !oglindaElement) clase.push('tema-invers')
  } else if (t.miscare === 'balans') {
    clase.push('tema-balans')
  } else if (t.miscare === 'model') {
    repeta = jos ? 'repeat-x' : 'repeat'
    x = '0'
    y = jos ? '100%' : '0'
    if (plutire) clase.push('tema-pluteste')
    else clase.push(ninge ? 'tema-cade' : 'tema-deriva')
    if (!ninge && !plutire && spreStanga) clase.push('tema-invers')
  } else if (!jos && t.sursa === 'imagine') {
    marime = 'cover' // o imagine statică pe fundal îl acoperă tot
  }
  if (t.sursa === 'imagine') clase.push('tema-pixeli')

  // vălul de estompare stă deasupra desenului, ca textul paginii să rămână lizibil
  const val = t.estompare > 0
    ? `linear-gradient(color-mix(in srgb, var(--color-canvas) ${t.estompare}%, transparent), color-mix(in srgb, var(--color-canvas) ${t.estompare}%, transparent))`
    : null
  const straturi = (strat: string, desen: string) => (val ? `${strat}, ${desen}` : desen)

  const style = {
    '--lat': `${lat}px`,
    '--inalt': `${h}px`,
    '--durata': `${Math.max(2, t.durata_s)}s`,
    '--pasi': String(Math.max(8, Math.round(t.durata_s * 6))),
    '--y': y,
    ...(plutire ? { '--vx': String(plutire[0] * (spreStanga ? -1 : 1)), '--vy': String(plutire[1]) } : {}),
    backgroundColor: 'var(--color-canvas)',
    backgroundImage: straturi(val ?? '', url),
    backgroundRepeat: straturi('repeat', repeta),
    backgroundSize: straturi('auto', marime),
    backgroundPositionX: straturi('0', x),
    backgroundPositionY: straturi('0', y),
    ...(oglindaElement ? { transform: 'scaleX(-1)' } : {}),
  } as CSSProperties
  return { className: clase.join(' '), style }
}

/* trei rânduri de valuri pixel: mărimea pixelului, poziția și viteza diferă */
const VALURI: { clasa: string; stil: CSSProperties }[] = [
  { clasa: 'bg-accent/35', stil: { '--wave-px': '8px', top: 0, animationDuration: '6s' } as CSSProperties },
  { clasa: 'bg-ink/60', stil: { '--wave-px': '4px', top: 18, animationDuration: '2.4s' } as CSSProperties },
  { clasa: 'bg-accent', stil: { '--wave-px': '6px', top: 8, animationDuration: '4s' } as CSSProperties },
]

/* Banda animată de deasupra footerului: valurile implicite sau tema perioadei. */
export function ScenaFooter({ tema }: { tema: TemaPublica | null }) {
  const strat = stratTema(tema, 'footer')
  if (!strat) {
    return (
      <div className="relative h-12 overflow-hidden" aria-hidden="true">
        {VALURI.map((v) => (
          <div key={v.clasa} className={`pixel-wave ${v.clasa}`} style={v.stil} />
        ))}
      </div>
    )
  }
  const desen = <div className={`absolute inset-0 ${strat.className}`} style={{ ...strat.style, backgroundColor: 'transparent' }} />
  const inaltime = { height: tema!.inaltime_px + 8 }
  const link = linkSigur(tema!.link)
  if (link) {
    // banda întreagă duce la link: desenul se mișcă (e un fundal animat), deci nu are un contur fix
    return (
      <a
        href={link}
        target="_blank"
        rel="noopener noreferrer"
        title={`${tema!.nume} · ${new URL(link).hostname}`}
        aria-label={`${tema!.nume}: deschide ${new URL(link).hostname} într-o filă nouă`}
        className="relative block cursor-pointer overflow-hidden focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-gold"
        style={inaltime}
      >
        {desen}
      </a>
    )
  }
  return (
    <div className="relative overflow-hidden" style={inaltime} aria-hidden="true">
      {desen}
    </div>
  )
}

/* Doar adrese http(s) valide; orice altceva (de ex. o ciornă alterată cu javascript:) e ignorat. */
function linkSigur(v: string | null | undefined): string | null {
  if (!v) return null
  try {
    const u = new URL(v)
    return u.protocol === 'https:' || u.protocol === 'http:' ? u.href : null
  } catch {
    return null
  }
}
