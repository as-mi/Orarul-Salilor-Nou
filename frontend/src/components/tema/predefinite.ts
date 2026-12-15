/* Desenele pixel art ale temelor predefinite. Fiecare e un bitmap scris ca text (un caracter =
   un pixel, „.” = transparent), transformat într-un SVG cu `crispEdges`. SVG-ul se folosește ca
   imagine de fundal (data: URL), deci aceeași pictură merge și în footer, și pe fundalul paginii. */

export type CheiePredefinita = 'sanie' | 'dubita' | 'zapada' | 'valuri' | 'stele'

export const ETICHETE_PREDEFINITE: Record<CheiePredefinita, string> = {
  sanie: 'Sania lui Moș Crăciun',
  dubita: 'Dubiță cu text (Caravana EDU)',
  zapada: 'Ninsoare',
  valuri: 'Valuri (implicit în footer)',
  stele: 'Cer cu stele (fundalul implicit)',
}

const PALETA: Record<string, string> = {
  r: '#e63946', R: '#a01e2d', w: '#f1f1f1', k: '#1b1b2f', K: '#464655', G: '#9696a5', l: '#c8c8d7',
  b: '#8b5a2b', s: '#f4c7a1', y: '#ffd23f', g: '#2a9d8f', n: '#ff3c3c', c: '#4cc9f0', C: '#2878aa',
}

export type Sprite = { url: string; latime: number; inaltime: number }

function svg(randuri: string[]): Sprite {
  const w = Math.max(...randuri.map((r) => r.length))
  const h = randuri.length
  const bucati: string[] = []
  randuri.forEach((rand, y) => {
    const r = rand
    // pixelii vecini de aceeași culoare devin un singur dreptunghi: SVG-ul rămâne mic
    let x = 0
    while (x < r.length) {
      const c = r[x]
      let n = 1
      while (x + n < r.length && r[x + n] === c) n++
      // înălțimea puțin peste 1: la scări fracționare rândurile nu mai lasă o linie subțire între ele
      if (PALETA[c]) bucati.push(`<rect x='${x}' y='${y}' width='${n}' height='1.06' fill='${PALETA[c]}'/>`)
      x += n
    }
  })
  const cod = `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 ${w} ${h}' width='${w}' height='${h}' shape-rendering='crispEdges'>${bucati.join('')}</svg>`
  return { url: `url("data:image/svg+xml,${encodeURIComponent(cod)}")`, latime: w, inaltime: h }
}

/* Moș Crăciun în sanie, trasă de doi reni (privește spre dreapta). */
const SANIE = [
  '......................................................b.b.',
  '...........................b.b.......................bbb..',
  '...........rrrw.............bbb........................bb..',
  '..........rrrr.w...........bbkb.....................bbkbn.',
  '.........wwwwww............bbbbn...................bbbb...',
  '.........sskss.......bbbbbbbbb...........bbbbbbbbbbbbb....',
  '........wwwwwww.....bbbbbbbbbb..........bbbbbbbbbbbbb.....',
  '...ggg..rwwwwwr..yyybbbbbbbbb.yyyyyyyyyybbbbbbbbbbbb......',
  '..ggggyrrrrrrrrry...yb.b...b.b..........b.b.....b.b.......',
  '.gggggrrkkrrrrrr...y.b..b..b..b.........b..b....b..b......',
  'rrrrrrrrrrrrrrrrr.y.',
  'rrrrrrrrrrrrrrrrr...',
  '.RRRRRRRRRRRRRRR....',
  '..y.....y....y..y...',
  'yyyyyyyyyyyyyyyyyy..',
  '................yy..',
]

/* Litere de 3×5 pixeli pentru textul de pe dubiță. */
const FONT: Record<string, string[]> = {
  A: ['010', '101', '111', '101', '101'], B: ['110', '101', '110', '101', '110'], C: ['011', '100', '100', '100', '011'],
  D: ['110', '101', '101', '101', '110'], E: ['111', '100', '110', '100', '111'], F: ['111', '100', '110', '100', '100'],
  G: ['011', '100', '101', '101', '011'], H: ['101', '101', '111', '101', '101'], I: ['111', '010', '010', '010', '111'],
  J: ['001', '001', '001', '101', '010'], K: ['101', '101', '110', '101', '101'], L: ['100', '100', '100', '100', '111'],
  M: ['101', '111', '111', '101', '101'], N: ['110', '101', '101', '101', '101'], O: ['010', '101', '101', '101', '010'],
  P: ['110', '101', '110', '100', '100'], Q: ['010', '101', '101', '110', '011'], R: ['110', '101', '110', '101', '101'],
  S: ['011', '100', '010', '001', '110'], T: ['111', '010', '010', '010', '010'], U: ['101', '101', '101', '101', '011'],
  V: ['101', '101', '101', '101', '010'], W: ['101', '101', '111', '111', '101'], X: ['101', '101', '010', '101', '101'],
  Y: ['101', '101', '010', '010', '010'], Z: ['111', '001', '010', '100', '111'],
  0: ['111', '101', '101', '101', '111'], 1: ['010', '110', '010', '010', '111'], 2: ['110', '001', '010', '100', '111'],
  3: ['110', '001', '010', '001', '110'], 4: ['101', '101', '111', '001', '001'], 5: ['111', '100', '110', '001', '110'],
  6: ['011', '100', '111', '101', '111'], 7: ['111', '001', '010', '010', '010'], 8: ['111', '101', '111', '101', '111'],
  9: ['111', '101', '111', '001', '110'], '!': ['010', '010', '010', '000', '010'], '-': ['000', '000', '111', '000', '000'],
  '.': ['000', '000', '000', '000', '010'], ' ': ['000', '000', '000', '000', '000'],
}

function text3x5(text: string): string[] {
  // diacriticele devin litera de bază („Ă” → „A”): fontul are doar majusculele simple
  const curat = text.normalize('NFD').replace(/[̀-ͯ]/g, '').toUpperCase().slice(0, 40)
  const randuri = ['', '', '', '', '']
  for (const ch of curat) {
    const g = FONT[ch] ?? FONT[' ']
    g.forEach((r, i) => (randuri[i] += r.replace(/1/g, 'r').replace(/0/g, '.') + '.'))
  }
  return randuri.map((r) => r.slice(0, -1))
}

const oglinda = (randuri: string[]) => {
  const w = Math.max(...randuri.map((r) => r.length))
  return randuri.map((r) => r.padEnd(w, '.').split('').reverse().join(''))
}

/* Dubiță albă cu textul pe lateral; cutia se lungește după text. Spre stânga, cabina trece în
   stânga, dar textul rămâne de citit (nu se oglindește). */
function dubita(text: string, oglindit: boolean): string[] {
  const t = text3x5(text || ' ')
  const tw = t[0].length
  const corp = Math.max(tw + 8, 24)
  const cabina = [
    'CCCCCC.....', 'cccccCC....', 'ccccccCC...', 'cccccccCC..', 'ccccccccCC.', 'wwwwwwwwwwC',
    'wwwwwwwwwwC', 'wwwwwwwwwwy', 'wwwwwwwwwwy', 'wwwwwwwwwwC', 'CCCCCCCCCCC', 'KKKKKKKKKKK',
  ]
  let out = ['.' + 'C'.repeat(corp - 1) + cabina[0]]
  for (let i = 1; i < 10; i++) out.push('C' + 'w'.repeat(corp - 1) + cabina[i])
  out.push('C'.repeat(corp) + cabina[10])
  out.push('K'.repeat(corp) + cabina[11])
  const W = out[0].length
  if (oglindit) out = oglinda(out)
  const sus = 3
  const st0 = 1 + Math.floor((corp - 1 - tw) / 2)
  const st = oglindit ? W - st0 - tw : st0
  for (let i = 0; i < 5; i++) {
    const r = out[sus + i].split('')
    t[i].split('').forEach((c, x) => c !== '.' && (r[st + x] = c))
    out[sus + i] = r.join('')
  }
  const roata = ['.KKKK.', 'KKGGKK', 'KGllGK', 'KKGGKK', '.KKKK.']
  const poz = [4, W - 10]
  roata.forEach((rand, j) => {
    const idx = out.length - 2 + j
    const r = (idx < out.length ? out[idx] : '.'.repeat(W)).split('')
    poz.forEach((p) => rand.split('').forEach((c, x) => c !== '.' && (r[p + x] = c)))
    if (idx < out.length) out[idx] = r.join('')
    else out.push(r.join(''))
  })
  return out
}

/* Fulgi rari pe un pătrat de 32×32: repetat și mișcat în jos, ninge. */
const ZAPADA = (() => {
  const r = Array.from({ length: 32 }, () => '.'.repeat(32).split(''))
  const fulgi: [number, number, string][] = [
    [3, 2, 'w'], [17, 5, 'l'], [27, 1, 'w'], [9, 11, 'l'], [22, 13, 'w'], [1, 19, 'w'], [14, 21, 'l'],
    [29, 18, 'l'], [6, 27, 'w'], [20, 29, 'w'], [11, 4, 'l'], [25, 24, 'l'],
  ]
  fulgi.forEach(([x, y, c]) => (r[y][x] = c))
  // câțiva fulgi mai mari, în cruce
  ;[[17, 5], [9, 21], [26, 26]].forEach(([x, y]) => {
    r[y][x] = 'w'; r[y - 1][x] = 'l'; r[y + 1][x] = 'l'; r[y][x - 1] = 'l'; r[y][x + 1] = 'l'
  })
  return r.map((x) => x.join(''))
})()

const cache = new Map<string, Sprite>()

/* Desenul unei teme predefinite. `oglindit`: privește spre stânga (când merge spre stânga). */
export function spritePredefinit(cheie: CheiePredefinita, text: string | null, oglindit = false): Sprite | null {
  if (cheie === 'valuri' || cheie === 'stele') return null // desenate de componentele implicite
  const k = `${cheie}|${text ?? ''}|${oglindit}`
  let s = cache.get(k)
  if (!s) {
    const randuri = cheie === 'sanie' ? (oglindit ? oglinda(SANIE) : SANIE) : cheie === 'dubita' ? dubita(text ?? '', oglindit) : ZAPADA
    s = svg(randuri)
    cache.set(k, s)
  }
  return s
}
