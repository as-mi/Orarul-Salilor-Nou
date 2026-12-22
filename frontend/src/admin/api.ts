export { ApiError, api, useApi } from '../lib/http'

/* Anul universitar al unei zile: de pe 30 septembrie începe anul nou. */
export function anUniversitarAl(zi: Date = new Date()): string {
  const y = zi.getFullYear()
  const nou = zi.getMonth() > 8 || (zi.getMonth() === 8 && zi.getDate() >= 30)
  const inceput = nou ? y : y - 1
  return `${inceput}-${inceput + 1}`
}

export function dataRo(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split('-')
  return `${d}.${m}.${y}`
}

export function dataOraRo(iso: string): string {
  return `${dataRo(iso)} ${iso.slice(11, 16)}`
}

// ── tipuri ────────────────────────────────────────────────────────────────

export type Termen = {
  an: string
  termen: string
  zile_ramase: number
  configurat: boolean
  stare: 'ok' | 'de_completat' | 'intarziat'
}

/* Overview: câte un bloc pe secțiune, în ordinea din meniu; null = contul n-are acces la ea. */
export type Overview = {
  citire: {
    in_lucru: number
    ultima: { id: number; an: string; semestru: number; stare: 'asteapta' | 'ruleaza' | 'gata' | 'esuat'; creat_la: string; terminat_la: string | null } | null
  } | null
  sesizari: { noi: number } | null
  sali: {
    azi: number
    blocate: number
    urmatoare: { data: string; de: string; pana: string; sala: string; motiv: string | null }[]
  } | null
  structura: { termene: Termen[] } | null
  calendar: {
    luna: number
    urmatoare: { id: number; titlu: string; inceput: string; toata_ziua: boolean; fara_sfarsit: boolean; public: boolean }[]
  } | null
  utilizatori: { total: number; pe_rol: Partial<Record<'student' | 'voluntar' | 'profesor' | 'admin', number>> } | null
  voluntari: {
    total: number
    /* fără departament încă */
    fara: number
    departamente: { id: number; nume: string; culoare: string; n: number }[]
    /* emailuri din import fără cont încă: primesc departamentul la prima conectare */
    presetate: number
  } | null
  interfata: {
    fundal: string | null
    footer: string | null
    urmatoarea: { data: string; fundal: string | null; footer: string | null } | null
  } | null
  incarcare: {
    perioada: { an: string; semestru: number; implicita: boolean } | null
    ultimul_import: { an: string; semestru: number; sursa: string; ingestat_la: string | null } | null
    numere: Record<'ore' | 'grupe' | 'sali' | 'profesori' | 'materii', number>
  } | null
}

export type Problema = { linie: number | null; coloana: string | null; mesaj: string }

export type Previzualizare = {
  an: string
  semestru: number
  fisier: string
  valid: boolean
  randuri: number
  activitati: number
  legaturi: number
  erori: Problema[]
  total_erori: number
  avertismente: Problema[]
  total_avertismente: number
  arbore: Partial<Record<'specializare' | 'serie' | 'grupa' | 'semigrupa' | 'optional', number>>
  formatiuni: { nume: string; nivel: string; cale: string; randuri: number; tinte: string[] }[]
  noi: { profesori: string[]; sali: { nume: string; tip: string }[]; materii: string[] }
  inlocuieste: { ore_existente: number }
  /* doar la citirile de pe site */
  tutoriate?: { de_aplicat: number; avertismente: string[] } | null
  sali_tabel?: number
}

export type RezultatImport = {
  rezultat: {
    id_perioada: number
    ore_sterse: number
    ore_inserate: number
    legaturi: number
    noduri_create: number
    noduri_sterse: number
    profesori_noi: number
    sali_noi: number
    materii_noi: number
  }
  avertismente: number
  /* citirea web: câte corecturi a învățat memoria din import (null = n-a mers) */
  invatate?: number | null
  /* doar la citirile de pe site */
  locuri?: { completate: number; adaugate: string[] } | null
  tutoriate_aplicate?: number | null
  eroare_extra?: string
}

export type Perioade = {
  perioade: { id: number; an: string; semestru: number; implicita: boolean; ore: number }[]
  efectiva: number | null
}

export type Istoric = { an: string; semestru: number; fel: string; sursa: string; ingestat_la: string | null }[]

export type PerioadaStructura = {
  id: number
  fel: string
  semestru: number | null
  nume: string | null
  data_inceput: string
  data_sfarsit: string
  saptamana: number | null
  pentru: string
}

export type Structura = {
  an: string
  limite: { min: string; max: string }
  perioade: PerioadaStructura[]
  lipsa: string[]
  configurat: boolean
  saptamani: { semestru: number | null; numar: number; paritate: 'SI' | 'SP'; intervale: [string, string][]; zile: number }[]
  termen: Termen
  vocabular: { feluri: Record<string, string>; pentru: Record<string, string> }
}

export type AniStructura = { azi: string; ani: { an: string; lipsa: string[] }[]; termene: Termen[] }

export type Coloana = {
  nume: string
  tip: string
  pk: boolean
  nenul: boolean
  unic: boolean
  fk: string[]
  sensibil: boolean
}

export type Tabela = {
  nume: string
  grup: string
  randuri: number
  coloane: Coloana[]
  unice_compuse: string[][]
}

export type Schema = { dialect: string; tabele: Tabela[] }

export type Randuri = {
  tabela: string
  coloane: string[]
  total: number
  limit: number
  offset: number
  randuri: unknown[][]
}

/* Citirea orarului de pe site-ul FMI */

export type LinkuriFmi = {
  url: string
  semestre: {
    semestru: number
    grupe?: { url: string; actualizat: string | null }
    profesori?: { url: string; actualizat: string | null }
  }[]
  semestru_curent: number | null
  avertismente: string[]
}

export type CitireWeb = {
  id: number
  an: string
  semestru: number
  url_grupe: string
  url_profesori: string
  /* opțional: orarul tutoriatelor (adaugă etapa 5) */
  url_tutoriate: string | null
  /* câte săli are tabelul oficial găsit în orar (0 = negăsit) */
  sali_tabel: number
  stare: 'asteapta' | 'ruleaza' | 'gata' | 'esuat'
  progres: string | null
  /* etapa curentă (de la 1, în `etape`) și cât din ea e gata */
  etapa: number | null
  etape: string[]
  pas: number | null
  total: number | null
  /* „HH:MM:SS mesaj”; în listă doar pentru citirile care rulează */
  jurnal: string[]
  inceput_la: string | null
  /* calculate de server: de cât timp rulează (sau cât a durat), de când n-a mai scris nimic */
  durata_s: number | null
  ultimul_pas_s: number | null
  eroare: string | null
  raport: string[]
  creat_la: string
  terminat_la: string | null
  creat_de: string | null
  randuri: number
  omise: number
  de_verificat: number
}

export type RandCitit = {
  id: number
  fel: 'orar' | 'tutoriat'
  formatiune: string
  zi: string
  ore: string
  profesor: string
  materie: string
  tip: string
  frecventa: string
  saptamani: string
  semigrupa: string
  sala: string
  sectiune: string
  incredere: number
  nesigure: string[]
  pagina: string
  confirmat: boolean
  omis: boolean
  /* câmpurile completate sau confirmate de memoria corecturilor */
  invatate: string[]
}

/* Memoria corecturilor: ce a învățat citirea din importurile trecute. */
export type CorecturaInvatata = {
  camp: string
  citit: string
  corect: string
  aparitii: number
  citiri: number
  /* greutatea pentru o citire nouă în perioada `tinta` (declin în timp × relevanța perioadei) */
  greutate: number
  /* „2026-2027 · sem. 1”, cele mai noi primele */
  perioade: string[]
  ultima: string | null
}
export type MemorieCorecturi = {
  tinta: { an: string; semestru: number } | null
  corecturi: CorecturaInvatata[]
  confirmari: number
}

export type CoadaCitire = {
  prag: number
  pagini: { pagina: string; formatiune: string; fel: 'orar' | 'tutoriat'; randuri: RandCitit[] }[]
}
