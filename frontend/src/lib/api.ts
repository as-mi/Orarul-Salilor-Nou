export type Roluri = { realm: string[]; client: string[] }

export type ProfesorRef = { id: number; nume: string }

/* `e_admin` = adminul din SSO (poate tot). `permisiuni` = cheile efective (din SSO și acordate
   din panou); `are_panou` = măcar una. Le verifică și backendul: aici doar ascundem secțiunile. */
export type UserInfo = {
  nume: string
  email: string | null
  roluri: Roluri
  e_admin: boolean
  rol: 'student' | 'voluntar' | 'profesor' | 'admin'
  profesor: ProfesorRef | null
  permisiuni: string[]
  are_panou: boolean
  /* voluntarii: id-ul departamentului lor și al departamentelor la care au făcut trainingul */
  departament: number | null
  traininguri: number[]
  alege_departament: boolean
}

export const poate = (u: UserInfo | null, cheie: string) => !!u && (u.e_admin || u.permisiuni.includes(cheie))

export async function fetchMe(): Promise<UserInfo | null> {
  try {
    const res = await fetch('/api/me', { credentials: 'same-origin' })
    if (!res.ok) return null
    return (await res.json()) as UserInfo
  } catch {
    return null
  }
}
