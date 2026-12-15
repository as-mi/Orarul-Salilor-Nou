/* Tipurile API-ului generatorului (/api/admin/generator). */

export type Vocabular = {
  categorii: Record<string, string>
  tipare: string[]
  feluri_profesor: string[]
  familii: Record<string, string>
  ponderi: Record<string, number>
  termeni: Record<string, string>
  zile: string[]
  ore: number[]
  implicit: { max_ore_zi: number; max_ore_legate: number; aliniere_pare: boolean }
}

export type PerioadaGen = { id: number; an: string; semestru: number; implicita: boolean; ore: number; cerinte: number }

export type Constatare = { nivel: 'eroare' | 'avertisment' | 'info'; fel: string; mesaj: string }

export type StareGen = {
  cerinte: number
  atomi: number
  profesori: number
  sali: number
  pachete: number
  straturi: { paritate: string; saptamani: number[] }[]
  preverificari: Constatare[]
}

export type Cerinta = {
  id: number
  materie: string
  tip: string
  durata: number
  tipar: string
  saptamani: string | null
  formatiune: string
  pachet: boolean
  semigrupa: string | null
  legate: string[]
  id_profesor: number | null
  profesor: string | null
  coprofesori: Coprofesor[]
  categorie_sala: string | null
  id_sala_fixa: number | null
  sala_fixa: string | null
  nr_studenti: number | null
  id_cerinta: number | null
  profesor_fixat: boolean
}

export type Resurse = {
  sali: {
    id: number
    nume: string
    tip: string
    categorie: string
    categorie_setata: string | null
    nr_locuri: number | null
    corp: string | null
    blocata: boolean
  }[]
  grupe: { id: number; nume: string; tip: string; nr_studenti: number | null; parinte: string | null }[]
  formatiuni: { id: number; nume: string; tip: string }[]
  pachete: { id: number; nume: string; alegeri: number }[]
  profesori: { id: number; nume: string; fel: string; ore: number; disponibilitate: boolean; cont: boolean }[]
}

export type OraDisp = { zi: string; ora: number; stare: 'indisponibil' | 'preferat' }

export type Rulare = {
  id: number
  fel: 'generare' | 'reoptimizare' | 'diagnostic'
  stare: 'in_asteptare' | 'ruleaza' | 'terminata' | 'esuata' | 'anulata'
  creata_la: string
  pornita_la: string | null
  terminata_la: string | null
  creata_de: string | null
  anulare: boolean
  id_varianta_baza: number | null
  id_varianta_rezultat: number | null
  etapa: string | null
  timp: number | null
  cost: number | null
  mesaj: string | null
  limita: number | null
}

export type ElementNucleu = { familie: string; eticheta: string; descriere: string }

export type RulareCompleta = Rulare & {
  config: Record<string, unknown>
  progres: { istoric?: [number, number][]; margine?: number | null; model?: { variabile: number; constrangeri: number } }
  rezultat: {
    stare?: string
    mesaj?: string
    preverificari?: Constatare[]
    conflicte?: { nucleu: ElementNucleu[]; minim: boolean; mesaj: string } | null
    etape?: Record<string, unknown>[]
  }
}

export type VariantaRez = {
  id: number
  nume: string
  sursa: 'generator' | 'orar_actual' | 'manual'
  creata_la: string
  cost: number | null
  valida: boolean | null
  incalcari: number
  publicata_la: string | null
}

export type Raport = {
  cost: number
  valida: boolean
  termeni: { cheie: string; eticheta: string; valoare: number }[]
  incalcari_pe_fel: { fel: string; eticheta: string; numar: number }[]
  incalcari: { fel: string; mesaj: string; activitati: number[] }[]
}

export type PlasareV = {
  id: number
  zi: string
  ora: number
  durata: number
  paritate: 'SI' | 'SP' | null
  bisapt: boolean
  id_sala: number | null
  sala: string | null
  blocat_timp: boolean
  blocat_sala: boolean
  materie: string
  tip: string
  eticheta: string
  pachet: boolean
  id_profesor: number | null
  ids_profesori?: number[]
  profesor: string | null
  categorie: string
  sali_eligibile: number[]
  atomi: number[]
}

export type VariantaDetaliu = VariantaRez & {
  raport: Raport | null
  plasari: PlasareV[]
  atomi: { id: number; nume: string; grupa: string }[]
  profesori: { id: number; nume: string }[]
  sali: { id: number; nume: string; categorie: string }[]
}

export type Efect = {
  inainte: { cost: number; incalcari: number; valida: boolean }
  dupa: { cost: number; incalcari: number; valida: boolean }
  noi: { fel: string; mesaj: string }[]
  rezolvate: number
  termeni: Record<string, number>
  salvat: boolean
}

export const ETICHETE_STARE: Record<Rulare['stare'], string> = {
  in_asteptare: 'în așteptare',
  ruleaza: 'rulează',
  terminata: 'terminată',
  esuata: 'eșuată',
  anulata: 'anulată',
}

export const ETICHETE_ETAPA: Record<string, string> = {
  preverificari: 'preverificări',
  constructiv: 'orar inițial',
  reparare: 'reparare',
  timp: 'model complet',
  diagnostic: 'diagnostic',
  sali: 'săli',
  integrat: 'timp + săli',
  lns: 'îmbunătățire (LNS)',
  gata: 'gata',
}

// ── campanii ─────────────────────────────────────────────────────────────

export type ParteCampanie = 'structura' | 'cerinte' | 'disponibilitate' | 'setari'

export type SursaCampanie = {
  id: number
  an: string
  semestru: number
  grupe: number
  ore: number
  cerinte: number
  plan: number
  disponibilitate: number
  rulari: number
}

export type RaportCampanie = {
  id_perioada: number
  creata: boolean
  structura: { create?: number; refolosite?: number; pachete?: number; acelasi_an?: boolean }
  cerinte: { fel?: 'copiat' | 'dedus'; linii?: number; cu_echipa?: number; activitati?: number; avertismente?: string[] }
  disponibilitate: { profesori?: number; ore?: number; pastrati?: number }
  setari: { copiate?: boolean; din_rularea?: number }
  avertismente: string[]
}

export type Nod = {
  id: number
  nume: string
  tip: 'specializare' | 'serie' | 'grupa' | 'semigrupa' | 'optional'
  parinte: number | null
  slug: string
  specializare: string | null
  an_studiu: number | null
  nr_studenti: number | null
}

export type FelNomenclator = 'materii' | 'sali' | 'profesori'
export type ElementNomenclator = { id: number; nume: string; detaliu: string | null; existent?: boolean }

/* Un profesor în plus lângă titular: cu săptămâni („sapt 8-14”) predă doar atunci, iar
   titularul restul; fără săptămâni predau împreună. */
export type Coprofesor = { id_profesor: number; nume?: string; saptamani: string | null }

export type MembruEchipa = { id_profesor: number; nume?: string; max_ore: number | null }

export type LiniePlan = {
  id: number
  id_materie: number
  materie: string
  id_formatiune: number
  formatiune: string
  tip_formatiune: Nod['tip'] | null
  tip: 'curs' | 'seminar' | 'laborator' | 'proiect'
  nivel: 'formatiune' | 'grupa' | 'semigrupa'
  durata: number
  tipar: string
  saptamani: string | null
  categorie_sala: string | null
  id_sala_fixa: number | null
  sala_fixa: string | null
  id_profesor: number | null
  profesor: string | null
  coprofesori: (Coprofesor & { nume: string })[]
  echipa: (MembruEchipa & { nume: string })[]
  legate: { id: number; nume: string }[]
  tinte: number
  activitati: { id: number; formatiune: string; id_profesor: number | null; profesor: string | null; fixat: boolean }[]
}

export type RaportRepartizare = {
  repartizate: number
  schimbate: number
  neatribuite: string[]
  incarcare: { id: number; nume: string; ore: number; disponibile: number }[]
  supraincarcati: string[]
}

export type PrevizualizareDisp = {
  valid: boolean
  randuri: number
  probleme: { linie: number | null; coloana: string | null; mesaj: string }[]
  profesori: {
    id: number
    nume: string
    nume_csv: string
    indisponibil: number
    preferat: number
    actiune: 'nou' | 'inlocuieste' | 'sarit'
  }[]
  necunoscuti: { nume: string; linii: number[] }[]
  ambigui: { nume: string; candidati: string[] }[]
}

export type StareDisp = {
  profesori: { id: number; nume: string; implicat: boolean; sursa: string | null; completata_la: string | null }[]
  completati: number
  lipsa: number
}
