import { useCallback, useEffect, useState } from 'react'

/* Apelurile către backend. Erorile FastAPI ({detail}) devin mesaje lizibile. */

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message)
  }
}

async function cerere<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, { credentials: 'same-origin', ...init })
  } catch {
    throw new ApiError('serverul nu răspunde', 0)
  }
  if (!res.ok) {
    let mesaj = `eroare ${res.status}`
    try {
      const j = await res.json()
      if (typeof j.detail === 'string') mesaj = j.detail
      else if (Array.isArray(j.detail))
        mesaj = j.detail.map((d: { loc?: string[]; msg: string }) => `${d.loc?.slice(-1)[0] ?? ''}: ${d.msg}`).join('; ')
    } catch {
      /* răspuns fără JSON */
    }
    throw new ApiError(mesaj, res.status)
  }
  return (await res.json()) as T
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
})

export const api = {
  get: <T>(url: string) => cerere<T>(url),
  post: <T>(url: string, body?: unknown) => cerere<T>(url, json('POST', body)),
  put: <T>(url: string, body: unknown) => cerere<T>(url, json('PUT', body)),
  del: <T>(url: string) => cerere<T>(url, json('DELETE')),
  form: <T>(url: string, data: FormData) => cerere<T>(url, { method: 'POST', body: data }),
}

/* Citește un URL la montare și la `reincarca()`. */
export function useApi<T>(url: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const [seIncarca, setSeIncarca] = useState(url !== null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    if (url === null) return
    let anulat = false
    setSeIncarca(true)
    api
      .get<T>(url)
      .then((d) => {
        if (!anulat) {
          setData(d)
          setEroare(null)
        }
      })
      .catch((e: Error) => !anulat && setEroare(e.message))
      .finally(() => !anulat && setSeIncarca(false))
    return () => {
      anulat = true
    }
  }, [url, tick])

  const reincarca = useCallback(() => setTick((t) => t + 1), [])
  return { data, setData, eroare, seIncarca, reincarca }
}

