export type Saptamana = { numar: number; paritate: 'SI' | 'SP'; exact: boolean }
export type PerioadaPublica = { an: string; semestru: number }

export type GrupaOptiune = {
  slug: string
  nume: string
  nivel: 'licenta' | 'master'
  domeniu: string | null
  an: number | null
  semigrupe: string[]
}

/* „Orarul meu” (GET/PUT /api/eu/grupa) */
export type GrupaMea = { slug: string; nume: string; an_universitar: string; an_studiu: number | null; semigrupe: string[] }
export type PropunereGrupa = { slug: string; nume: string; semigrupe: string[]; semigrupa: string | null }
export type RaspunsGrupaMea = {
  grupa: GrupaMea | null
  semigrupa: string | null
  an_curent: string | null
  /* grupa salvată e dintr-un an universitar trecut */
  invechita: boolean
  propunere: PropunereGrupa | null
}

export type Optiuni = {
  perioada: PerioadaPublica | null
  domenii: Record<string, string>
  grupe: GrupaOptiune[]
  sali: { slug: string; nume: string; tip: string }[]
  profesori: { slug: string; nume: string }[]
}

export type Activitate = {
  id: number
  zi: string
  inceput: string
  sfarsit: string
  materie: string
  denumire: string | null
  tip: string | null
  profesor: string | null
  profesor_slug: string | null
  /* toți profesorii („A / B”): titularul întâi; `saptamani` doar la cei care nu predau tot */
  profesori: { nume: string; slug: string; saptamani: string | null }[]
  sala: string | null
  sala_slug: string | null
  frecventa: 'SI' | 'SP' | null
  saptamani: string | null
  semigrupa: string | null
  /* diviziunea internă a unui opțional: `seria_1` (cursul), `sgr_11` (laboratorul subgrupei) */
  sectiune: string | null
  pentru: string
  pentru_tip: string
  se_tine: boolean | null
  /* doar în „Orarul meu”: ora e scoasă de student (se poate repune) */
  ascunsa?: boolean
  /* doar în „Orarul meu”: ora e adăugată din altă grupă (urmează orarul oficial al acelei grupe) */
  adaugata?: { id: number; sursa: string; slug: string }
  /* doar la tutoriate: un anunț al tutorelui din ultimele 7 zile */
  anunt_nou?: boolean
  /* doar la tutoriate: ședința din săptămâna curentă e anulată sau mutată */
  exceptie_saptamana?: 'anulat' | 'mutat' | null
  /* doar în „Orarul meu”: tutoriat ținut de cont (apare mereu) */
  tinut?: boolean
}

/* „Orarul meu” personalizat (`/api/eu/orar`): orarul grupei contului, cu orele scoase marcate,
   orele adăugate din alte grupe și cele adăugate care nu se mai găsesc (`lipsa`). */
export type OrarulMeu = Orar & {
  grupa: { slug: string; nume: string }
  ascunse: string[]
  tutoriate_alese: string[]
  lipsa: { id: number; eticheta: string; slug: string }[]
}

export type Orar = {
  perioada: PerioadaPublica
  titlu: string
  subtitlu: string
  saptamana_curenta: Saptamana | null
  activitati: Activitate[]
  semigrupe?: string[]
  semigrupa?: string | null
  /* doar pe orarul unei săli: rezervările viitoare arătate acolo și vizibile pentru cine se uită */
  rezervari?: RezervarePublica[]
}

export type RezervarePublica = {
  id: number
  data: string
  repeta_pana: string | null
  ora_inceput: string
  ora_sfarsit: string
  motiv: string
  public: boolean
  publicuri: { tip: string; valoare: string; eticheta: string }[]
}

export type Ocupare = {
  perioada: PerioadaPublica
  ore_disponibile: number
  sali: { slug: string; nume: string; nr_locuri: number | null; blocata: boolean; ore: number; ocupare: number }[]
}

export type SaliLibere = {
  perioada: PerioadaPublica
  zi: string
  data: string
  de_la: string
  pana_la: string
  saptamana: Saptamana | null
  nedidactica: boolean
  perioada_zilei: string | null
  libere: { slug: string; nume: string; nr_locuri: number | null }[]
  ocupate: number
}

export const ZILE_AFISARE: Record<string, string> = {
  Luni: 'Luni',
  Marti: 'Marți',
  Miercuri: 'Miercuri',
  Joi: 'Joi',
  Vineri: 'Vineri',
  Sambata: 'Sâmbătă',
  Duminica: 'Duminică',
}
