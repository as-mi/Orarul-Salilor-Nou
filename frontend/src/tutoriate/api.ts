/* Contractul API al tutoriatelor: oglinda tipurilor din backend/app/tutoriate/schema.py.
   O schimbare acolo se face și aici. */

import type { Activitate } from '../orar/api'

export type StareCampanie = 'draft' | 'recrutare_deschisa' | 'selectie_si_planificare' | 'activ' | 'sesiune_incheiata'
export type TipIntrebare = 'text' | 'single' | 'multi'
export type StareAplicatie = 'in_asteptare' | 'acceptat' | 'asteptare' | 'respins'
export type StareDerogare = 'ceruta' | 'aprobata' | 'respinsa'
export type StareSlot = 'nu_pot' | 'nu_prefer'
export type Zi = 'Luni' | 'Marti' | 'Miercuri' | 'Joi' | 'Vineri'
export type FelExceptie = 'anulat' | 'mutat'
export type StareRulare = 'in_asteptare' | 'ruleaza' | 'terminata' | 'esuata' | 'anulata'

/* ---------------------------------------------------------------- campania */

export type Campanie = {
  id: number
  an_univ: string
  semestru: number
  stare: StareCampanie
  creat_de: string
  creat_la: string
  nr_pozitii: number
  nr_aplicatii: number
  nr_aplicatii_noi: number
  /** Ultima publicare, cu materiile de gestionat manual confirmate explicit (null = nimic de confirmat). */
  confirmare_publicare: { materii: string[]; de: string; la: string } | null
  /** Termenul-limită al aplicațiilor (#45), ISO în UTC; null = fără termen. */
  termen_aplicare: string | null
  /** Formularul primește acum aplicații (recrutare deschisă și termenul netrecut). */
  accepta_aplicatii: boolean
}

export type CampanieNoua = { an_univ: string; semestru: number }
export type Pas = { text: string; facut: boolean }
export type StareCampanieDetaliu = { campanie: Campanie; tranzitii: StareCampanie[]; pasi: Pas[] }
export type Tranzitie = { stare: StareCampanie }
export type Campanii = { campanii: Campanie[] }
/** Ce se pierde la ștergerea unei campanii (#56); `pierde_date` = are aplicații sau tutoriate publicate. */
export type BilantStergere = {
  nr_pozitii: number
  nr_intrebari: number
  nr_aplicatii: number
  nr_tutoriate: number
  nr_rulari: number
  pierde_date: boolean
}

/* ---------------------------------------------------------------- pozițiile */

export type Pozitie = {
  id: number
  id_materie: number
  materie: string
  specializare: string
  an_studiu: number
  serii: string[]
  nr_tutoriate: number
  nr_tutori: number
  /* 2 la INFO, 1 la MATE și CTI */
  max_tutoriate: number
  /** De ce depășește limita specializării (#43). */
  motiv_peste_limita: string | null
}

export type PozitieNoua = { id_materie: number; specializare: string; an_studiu: number; serii?: string[]; nr_tutoriate?: number }
export type PozitieModificare = { serii?: string[] | null; nr_tutoriate?: number | null }

export type MaterieOrar = {
  id_materie: number
  materie: string
  specializare: string
  an_studiu: number
  serii: string[]
  id_pozitie: number | null
  max_tutoriate: number
}

export type Pozitii = { pozitii: Pozitie[] }
/** Răspunsul la „Deschide o poziție la toate” (#53): câte poziții noi s-au deschis. */
export type PozitiiDeschise = Pozitii & { deschise: number }
export type MateriiOrar = { materii: MaterieOrar[] }

/* ---------------------------------------------------------------- formularul */

export type Intrebare = { id: number; ordine: number; tip: TipIntrebare; text: string; obligatorie: boolean; optiuni: string[] }
export type IntrebareNoua = { tip: TipIntrebare; text: string; obligatorie?: boolean; optiuni?: string[] }
export type OrdineIntrebari = { ids: number[] }
export type Intrebari = { intrebari: Intrebare[]; editabil: boolean; nr_aplicatii: number }

/* ---------------------------------------------------------------- înscrierea */

export type PozitiePublica = {
  id: number
  materie: string
  specializare: string
  an_studiu: number
  eligibil: boolean
  motiv: string | null
  /* cine predă materia în orar: sugestii pentru profesorul la care ai luat nota */
  profesori: string[]
}

export type GrupaOptiune = { id: number; nume: string }

export type Certificat = { nume: string; marime: number; incarcat_la: string }
export type SlotDisponibilitate = { zi: Zi; slot: number; stare: StareSlot }
export type MaterieAleasa = { id_pozitie: number; justificare_derogare?: string | null }
export type Raspunsuri = Record<string, string | string[]>
export type AplicatieTrimisa = { raspunsuri: Raspunsuri; materii: MaterieAleasa[]; disponibilitate: SlotDisponibilitate[] }

export type MaterieAplicatie = {
  id_pozitie: number
  materie: string
  eligibil: boolean
  stare_derogare: StareDerogare | null
  justificare: string | null
  fortat: boolean
  alocat: boolean
  nota_obtinuta: number | null
  tip_sala: TipSalaAplicatie | null
  profesor: string | null
  /** Decizia pe materie (#50); null = ca aplicația. */
  decizie: 'acceptat' | 'respins' | null
  /** Starea efectivă la materie. */
  stare: StareAplicatie
}

export type TipSala = 'seminar' | 'laborator'
export const TIPURI_SALA: Record<TipSala, string> = { seminar: 'Sală de seminar', laborator: 'Laborator' }
/** Sala cerută în aplicație: și „Nu contează” (#59), care nu cere laborator. */
export type TipSalaAplicatie = TipSala | 'oricare'
export const TIPURI_SALA_APLICATIE: Record<TipSalaAplicatie, string> = { ...TIPURI_SALA, oricare: 'Nu contează' }

/* Datele de contact, orele de practică și prietenii lăsați în formular. */
export type ContactTutor = {
  telefon: string | null
  email_contact: string | null
  ore_practica: number | null
  prieteni: string[]
  preda_engleza: boolean
  certificat: Certificat | null
}

export type AplicatieMea = ContactTutor & {
  id: number
  stare: StareAplicatie
  raspunsuri: Raspunsuri
  materii: MaterieAplicatie[]
  disponibilitate: SlotDisponibilitate[]
  modificat_la: string
}

export type Formular = {
  campanie: Campanie | null
  deschis: boolean
  motiv: string | null
  /* ce nu e în regulă cu grupa aleasă (lipsește, master); null = poate aplica */
  motiv_grupa: string | null
  grupa: string | null
  grupe: GrupaOptiune[]
  id_grupa: number | null
  email_cont: string | null
  /** Maximul orelor de practică declarate, după specializarea și anul grupei. */
  ore_practica_maxime: number
  certificat: Certificat | null
  /* INFO, anii 2 și 3: „sunt dispus să țin tutoriatul și în engleză” */
  intreaba_engleza: boolean
  intrebari: Intrebare[]
  pozitii: PozitiePublica[]
  zile: Zi[]
  sloturi: number[]
  ocupate: SlotDisponibilitate[]
  /** Orarul propriu, pentru „Vezi orarul meu” (#47). */
  orar: Activitate[]
  aplicatie: AplicatieMea | null
}

/* ---------------------------------------------------------------- selecția */

export type AplicatieRezumat = {
  id: number
  nume: string
  email: string | null
  grupa: string | null
  an_studiu: number | null
  stare: StareAplicatie
  eligibil: boolean
  derogare_ceruta: boolean
  materii: MaterieAplicatie[]
  nr_nu_pot: number
  nr_nu_prefer: number
  modificat_la: string
}

export type RaspunsAfisat = { intrebare: string; raspuns: string | string[] }
export type AplicatieDetaliu = AplicatieRezumat &
  ContactTutor & { raspunsuri: RaspunsAfisat[]; disponibilitate: SlotDisponibilitate[]; nota: string | null; punctaj: number | null; ore_practica_maxime: number }

/* ---------------------------------------------------------------- criteriile de selecție */

/** Orele de practică rămase, cu maximul specializării și anului (#57): „40 din 160”. */
export const oreRamase = (ore: number | null, maxim: number) => (ore === null ? '—' : `${ore} din ${maxim}`)

/** O materie aleasă de un candidat: nota, profesorul, sala și starea la ea (#62). */
export type MaterieCandidat = {
  id_pozitie: number
  materie: string
  specializare: string
  an_studiu: number
  nota: number | null
  profesor: string | null
  tip_sala: TipSalaAplicatie | null
  stare: StareAplicatie
}

export type CheieCriteriu = 'nota' | 'ore_practica' | 'nr_materii' | 'motivatie'
export type Criteriu = { cheie: CheieCriteriu; eticheta: string }
export type Criterii = { criterii: Criteriu[] }
export type CandidatPozitie = {
  rang: number
  id_aplicatie: number
  nume: string
  grupa: string | null
  stare: StareAplicatie
  nota: number | null
  profesor: string | null
  /** Orele de practică de care mai are nevoie, din maximul grupei lui (#57). */
  ore_practica: number | null
  ore_practica_maxime: number
  nr_materii: number
  /** Toate materiile alese de candidat, pentru „Extinde” (#62). */
  materii: MaterieCandidat[]
  punctaj: number | null
  poate_fi_alocat: boolean
  alocat: boolean
}
export type CandidatiPozitie = {
  id_pozitie: number
  materie: string
  specializare: string
  an_studiu: number
  nr_tutoriate: number
  criterii: Criteriu[]
  candidati: CandidatPozitie[]
}
export type PaginaAplicatii = { aplicatii: AplicatieRezumat[]; total: number; pagina: number; pe_pagina: number }
export type Evaluare = { stare?: StareAplicatie | null; nota?: string | null }
export type DecizieDerogare = { stare?: 'aprobata' | 'respinsa' | null; fortat?: boolean | null; nota?: string | null }
export type Alocare = { id_pozitii: number[] }

/* ---------------------------------------------------------------- planificarea */

export type Sedinta = { id_pozitie: number; materie: string; id_tutor: number; tutor: string; zi: Zi; slot: number; fixata: boolean; conflicte: number }
export type SedintaFixata = { id_pozitie: number; id_tutor: number; zi: Zi; slot: number }

export type AcoperireMaterie = {
  id_pozitie: number
  materie: string
  nr_tutoriate: number
  /* procentul studenților țintă care pot ajunge la un tutoriat; ținta e 100% */
  procent: number
  grupe_neacoperite: string[]
  /* nu toți studenții pot ajunge: responsabilii / CD-DD rezolvă de mână */
  de_gestionat: boolean
  motiv: string | null
}

/* grupe_pierdute: grupele care n-ar mai putea ajunge la materie dacă tutoriatul se mută aici */
export type Varianta = { zi: Zi; slot: number; grupe_pierdute: string[] }
/* Un tutoriat al propunerii: ședințele aceleiași poziții din același slot (1–3 tutori). */
export type TutoriatPropus = {
  id_pozitie: number
  materie: string
  zi: Zi
  slot: number
  id_tutori: number[]
  tutori: string[]
  tip_sala: TipSala
  rezerve: Varianta[]
}
export type RezultatPlanificare = {
  fezabil: boolean
  sedinte: Sedinta[]
  penalizare: number
  acoperire: AcoperireMaterie[]
  mesaj: string | null
  tutoriate: TutoriatPropus[]
}
export type PornireRulare = { id_campanie: number; confirmat?: boolean; limita_secunde?: number; fixate?: SedintaFixata[] }

export type Rulare = {
  id: number
  stare: StareRulare
  progres: number
  mesaj: string | null
  creat_la: string
  terminat_la: string | null
  rezultat: RezultatPlanificare | null
}

export type VerificareMutare = { sedinte: SedintaFixata[] }
export type Conflict = { id_pozitie: number; id_tutor: number; zi: Zi; slot: number; motiv: string }
export type RezultatVerificare = { conflicte: Conflict[]; acoperire: AcoperireMaterie[]; tutoriate: TutoriatPropus[]; de_confirmat: string[] }
export type Publicare = { sedinte: SedintaFixata[]; confirm_de_gestionat?: boolean }
export type RezultatPublicare = { publicate: number; campanie: Campanie }

/* ---------------------------------------------------------------- tutoriatele publicate */

export type Anunt = { id: number; text: string; autor: string | null; creat_la: string }
export type AnuntNou = { text: string }

export type Exceptie = {
  id: number
  data: string
  fel: FelExceptie
  data_noua: string | null
  inceput_nou: string | null
  sfarsit_nou: string | null
  sala_noua: string | null
  motiv: string
}

export type ExceptieNoua = {
  data: string
  fel: FelExceptie
  data_noua?: string | null
  inceput_nou?: string | null
  sfarsit_nou?: string | null
  id_sala_noua?: number | null
  sala_slug?: string | null
  motiv: string
}

export type TutoriatPublic = {
  id: number
  materie: string
  specializare: string
  serii: string[]
  an_studiu: number | null
  tutori: string[]
  zi: string
  inceput: string
  sfarsit: string
  sala: string | null
  sala_slug: string | null
  link_whatsapp: string | null
  link_github: string | null
  descriere: string | null
  ultimul_anunt: Anunt | null
  exceptii: Exceptie[]
  cheie: string
}

export type SerieMea = { specializare: string; an_studiu: number; serie: string }
export type TutoriatePublice = {
  campanie: Campanie | null
  sursa: 'campanie' | 'ocr' | 'nimic'
  tutoriate: TutoriatPublic[]
  serie_mea: SerieMea | null
  recrutare_deschisa: boolean
  /** Termenul-limită al recrutării deschise (#45), pentru numărătoarea inversă. */
  termen_aplicare: string | null
  alese: string[]
}
export type TutoriatMeu = TutoriatPublic & { urmatoarea_sedinta: string | null; anunturi: Anunt[]; toate_exceptiile: Exceptie[] }
export type TutoriateleMele = { tutoriate: TutoriatMeu[] }
export type TutoriatModificare = { link_whatsapp?: string | null; link_github?: string | null; descriere?: string | null }

/* ---------------------------------------------------------------- etichete comune */

export const STARI_CAMPANIE: Record<StareCampanie, string> = {
  draft: 'Ciornă',
  recrutare_deschisa: 'Recrutare deschisă',
  selectie_si_planificare: 'Selecție și planificare',
  activ: 'Activă',
  sesiune_incheiata: 'Sesiune încheiată',
}

export const STARI_APLICATIE: Record<StareAplicatie, string> = {
  in_asteptare: 'În așteptare',
  acceptat: 'Acceptat',
  asteptare: 'Listă de așteptare',
  respins: 'Respins',
}

export const STARI_DEROGARE: Record<StareDerogare, string> = { ceruta: 'Derogare cerută', aprobata: 'Derogare aprobată', respinsa: 'Derogare respinsă' }

export const URL_ADMIN = '/api/admin/tutoriate'
export const URL_PUBLIC = '/api/tutoriate'
