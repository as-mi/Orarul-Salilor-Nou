/* Desenele pixel art ale temelor predefinite. Fiecare e un bitmap scris ca text (un caracter =
   un pixel, „.” = transparent), transformat într-un SVG cu `crispEdges`. SVG-ul se folosește ca
   imagine de fundal (data: URL), deci aceeași pictură merge și în footer, și pe fundalul paginii. */

export type CheiePredefinita = 'sanie' | 'dubita' | 'zapada' | 'valuri' | 'stele' | 'frunze' | 'petale' | 'licurici'

export const ETICHETE_PREDEFINITE: Record<CheiePredefinita, string> = {
  sanie: 'Sania lui Moș Crăciun',
  dubita: 'Dubiță cu text (Caravana EDU)',
  zapada: 'Ninsoare',
  valuri: 'Valuri (implicit în footer)',
  stele: 'Cer cu stele (fundalul implicit)',
  frunze: 'Frunze care cad (toamnă)',
  petale: 'Petale de flori (primăvară)',
  licurici: 'Licurici (vară)',
}

const PALETA: Record<string, string> = {
  r: '#e63946', R: '#a01e2d', w: '#f1f1f1', k: '#1b1b2f', K: '#464655', G: '#9696a5', l: '#c8c8d7',
  b: '#8b5a2b', s: '#f4c7a1', y: '#ffd23f', g: '#2a9d8f', n: '#ff3c3c', c: '#4cc9f0', C: '#2878aa',
  // fundalurile anotimpurilor: culori stinse, puțin transparente, ca să nu obosească ochiul
  a: '#d9733f/.8', A: '#8a3a22/.8', o: '#e3a73f/.75', O: '#9c6a1e/.75', d: '#c2473a/.75', D: '#6e2219/.75',
  p: '#ffb7cf/.7', P: '#ffdce8/.7', Y: '#ffd23f/.8',
  f: '#f4ff9a/.95', H: '#b8f06a/.45', h: '#6ee06a/.18', i: '#d6f07a/.45',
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
      if (PALETA[c]) {
        const [culoare, opacitate] = PALETA[c].split('/')
        const op = opacitate ? ` fill-opacity='${opacitate}'` : ''
        bucati.push(`<rect x='${x}' y='${y}' width='${n}' height='1.06' fill='${culoare}'${op}/>`)
      }
      x += n
    }
  })
  const cod = `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 ${w} ${h}' width='${w}' height='${h}' shape-rendering='crispEdges'>${bucati.join('')}</svg>`
  return { url: `url("data:image/svg+xml,${encodeURIComponent(cod)}")`, latime: w, inaltime: h }
}

/* Moș Crăciun în sanie, trasă de doi reni (privește spre dreapta). */
const SANIE = [
  '....................................................',
  '...........................b.b.................b.b..',
  '...........rrrw.............bbb.................bbb.',
  '..........rrrr.w...........bbkb................bbkb.',
  '.........wwwwww............bbbbn...............bbbbn',
  '.........sskss.......bbbbbbbbb...........bbbbbbbbb..',
  '........wwwwwww.....bbbbbbbbbb..........bbbbbbbbbb..',
  '...ggg..rwwwwwr..yyybbbbbbbbb.yyyyyyyyyybbbbbbbbb...',
  '..ggggyrrrrrrrrry...yb.b...b.b...........b.b...b.b..',
  '.gggggrrkkrrrrrr...y.b..b..b..b..........b..b..b..b.',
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

/* Fulgi rari pe un pătrat de 64×64 (7 fulgi, așezați neregulat ca repetiția să nu se vadă):
   repetat și mișcat în jos, ninge. */
const ZAPADA = (() => {
  const r = Array.from({ length: 64 }, () => '.'.repeat(64).split(''))
  ;([[7, 5, 'w'], [41, 13, 'l'], [56, 38, 'w'], [23, 47, 'l']] as const).forEach(([x, y, c]) => (r[y][x] = c))
  // câțiva fulgi mai mari, în cruce
  ;[[29, 22], [12, 35], [49, 58]].forEach(([x, y]) => {
    r[y][x] = 'w'; r[y - 1][x] = 'l'; r[y + 1][x] = 'l'; r[y][x - 1] = 'l'; r[y][x + 1] = 'l'
  })
  return r.map((x) => x.join(''))
})()

/* Un pătrat de n×n cu desenele mici așezate pe el. Ce iese peste margine reapare în partea
   cealaltă, ca pătratul repetat să nu aibă cusături. */
function patrat(n: number, piese: [number, number, string[]][]): string[] {
  const r = Array.from({ length: n }, () => Array<string>(n).fill('.'))
  for (const [x, y, desen] of piese) {
    desen.forEach((rand, dy) =>
      rand.split('').forEach((c, dx) => {
        if (c !== '.') r[(y + dy) % n][(x + dx) % n] = c
      }),
    )
  }
  return r.map((x) => x.join(''))
}

const recoloreaza = (desen: string[], din: string, in_: string) =>
  desen.map((r) => r.replace(new RegExp(`[${din}]`, 'g'), (c) => in_[din.indexOf(c)]))

/* Toamna: patru frunze rare (rugină, ocru, roșu), cu nervura mai închisă. Cad în diagonală. */
const FRUNZA = ['..a..', '.aaa.', 'aaAaa', 'aaAaa', '.aAa.', '..A..']
const FRUNZA_OBLICA = ['...oo.', '..oooo', '.ooOoo', 'ooOoo.', 'oOoo..', 'O.....']
const ARTAR = ['...d...', '.d.d.d.', '.ddddd.', 'ddddddd', '..dDd..', '...D...']
const FRUNZE = patrat(64, [
  [6, 4, FRUNZA],
  [40, 12, FRUNZA_OBLICA],
  [22, 34, ARTAR],
  [52, 46, recoloreaza(FRUNZA_OBLICA, 'oO', 'aA')],
])

/* Primăvara: petale roz și câteva flori mici, purtate de vânt. */
const PETALA = ['.pp.', 'pPPp', '.pp.']
const PETALA_2 = ['..pp', '.pPp', 'pp..']
const FLOARE = ['.p.p.', 'ppPpp', '.PYP.', 'ppPpp', '.p.p.']
const PETALE = patrat(64, [
  [5, 6, PETALA],
  [30, 16, FLOARE],
  [52, 4, PETALA_2],
  [14, 38, PETALA_2],
  [44, 42, PETALA],
])

/* Vara: licurici (un punct luminos cu un halou verde) care urcă încet; printre ei, câteva puncte stinse. */
const LICURICI = ['..h..', '.hHh.', 'hHfHh', '.hHh.', '..h..']
const LICURICI_MIC = ['.h.', 'hfh', '.h.']
const LICURICI_DESEN = patrat(64, [
  [8, 10, LICURICI],
  [42, 4, ['i']],
  [50, 28, LICURICI_MIC],
  [20, 42, ['i']],
  [30, 52, LICURICI],
])

const DESENE_FUNDAL: Partial<Record<CheiePredefinita, string[]>> = {
  frunze: FRUNZE,
  petale: PETALE,
  licurici: LICURICI_DESEN,
}

/* Cum plutește fiecare desen de fundal, într-un ciclu: [pătrate în lateral, pătrate în jos].
   Negativ în jos = urcă. Lateral, sensul îl dă direcția temei. */
export const PLUTIRE: Partial<Record<CheiePredefinita, [number, number]>> = {
  frunze: [1, 2],
  petale: [1, 1],
  licurici: [1, -1],
}

const cache = new Map<string, Sprite>()

/* Desenul unei teme predefinite. `oglindit`: privește spre stânga (când merge spre stânga). */
export function spritePredefinit(cheie: CheiePredefinita, text: string | null, oglindit = false): Sprite | null {
  if (cheie === 'valuri' || cheie === 'stele') return null // desenate de componentele implicite
  const k = `${cheie}|${text ?? ''}|${oglindit}`
  let s = cache.get(k)
  if (!s) {
    const randuri =
      cheie === 'sanie' ? (oglindit ? oglinda(SANIE) : SANIE)
      : cheie === 'dubita' ? dubita(text ?? '', oglindit)
      : (DESENE_FUNDAL[cheie] ?? ZAPADA)
    s = svg(randuri)
    cache.set(k, s)
  }
  return s
}
