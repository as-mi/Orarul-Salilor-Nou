export type Roluri = { realm: string[]; client: string[] }

export type UserInfo = {
  nume: string
  email: string | null
  roluri: Roluri
  e_admin: boolean
}

export async function fetchMe(): Promise<UserInfo | null> {
  try {
    const res = await fetch('/api/me', { credentials: 'same-origin' })
    if (!res.ok) return null
    return (await res.json()) as UserInfo
  } catch {
    return null
  }
}
